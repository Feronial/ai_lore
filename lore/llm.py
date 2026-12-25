"""The one door in front of the model.

Every model call in this repository goes through this file. `ask` does four
jobs on each call: it writes a log line, works out the price, reuses a saved
answer when it has one (the cache), and refuses to pass a spending limit.
`count_tokens` only measures a text. It is free, so it only uses the cache.
"""

import hashlib
import json
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

REPO_ROOT = Path(__file__).resolve().parent.parent
PRICES_FILE = REPO_ROOT / "lore" / "prices.yaml"
CACHE_DIR = REPO_ROOT / ".cache"
LOG_FILE = REPO_ROOT / "data" / "logs" / "calls.jsonl"

# Used when the caller does not choose a limit for the length of the answer.
DEFAULT_MAX_OUTPUT_TOKENS = 1024

# The budget check must guess the size of a prompt before sending it. English
# text is roughly four characters per token. We assume three, so the guess
# leans high: for a spending guard, guessing too high is the safe mistake.
CHARACTERS_PER_TOKEN = 3

# How long to wait before each new try after a temporary error. Three waits
# mean at most three retries.
RETRY_WAITS_SECONDS = [2, 4, 8]

# HTTP status codes that mean "try again later": 429 is a rate limit (too many
# calls in a short time), the 500s are temporary trouble on the server.
TEMPORARY_ERROR_CODES = {429, 500, 502, 503, 504}

# USD spent on new calls since this Python process started. One process is one
# run, so this is what the budget limit is compared with.
spent_usd = 0.0

# Counting calls really sent since this Python process started. A count that
# comes from the cache is not added.
new_count_calls = 0


class BudgetExceededError(RuntimeError):
    """Raised when the next call could push spending past the budget limit."""


@dataclass
class ModelAnswer:
    """One answer from the model, with what it cost and how long it took."""

    text: str
    input_tokens: int  # everything we sent
    output_tokens: int  # everything the model wrote: visible text plus thinking
    thinking_tokens: int  # the hidden part of output_tokens
    input_cost_usd: float  # list price of what we sent
    thinking_cost_usd: float  # list price of the hidden thinking
    visible_output_cost_usd: float  # list price of the text we can read
    cost_usd: float  # the three costs above added together
    seconds: float  # how long the model took when the call was really made
    from_cache: bool  # True when no new call was made
    usage_warning: str = ""  # filled in when the token counts do not add up


def ask(prompt, model, sample=1, max_output_tokens=DEFAULT_MAX_OUTPUT_TOKENS, *, budget_usd):
    """Send a prompt to a model and return the answer with its cost.

    `sample` is never sent to the model. It only makes the cache treat two
    otherwise identical calls as different, so that asking the same question
    twenty times can give twenty separate answers.

    `budget_usd` is the most this run may spend. It must be given by name.
    """
    global spent_usd

    prices = _load_prices(model)
    cache_file = _cache_file(prompt, model, sample, max_output_tokens)

    if cache_file.exists():
        answer = _read_from_cache(cache_file)
        # A cached answer was paid for in an earlier run.
        added_to_spending_usd = 0.0
    else:
        # The check comes before the call, so a blocked call costs nothing.
        _check_budget(prompt, max_output_tokens, prices, budget_usd)
        answer = _get_new_answer(prompt, model, max_output_tokens, prices)
        _write_to_cache(cache_file, prompt, model, sample, max_output_tokens, answer)
        added_to_spending_usd = answer.cost_usd
        spent_usd = spent_usd + added_to_spending_usd

    _write_log_line(prompt, model, sample, max_output_tokens, answer, added_to_spending_usd)
    return answer


def count_tokens(text, model):
    """Return how many tokens a text is for a model, without asking for an answer.

    A token is a piece of text, often part of a word, that the model reads as
    one unit. Counting is free of charge, so there is no budget check here.
    """
    global new_count_calls

    cache_file = _count_cache_file(text, model)
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))["total_tokens"]

    total_tokens = _with_retries(_count_with_gemini, text, model)
    new_count_calls = new_count_calls + 1
    _write_count_to_cache(cache_file, text, model, total_tokens)
    return total_tokens


def _load_prices(model):
    """Read the input and output price of one model from prices.yaml."""
    all_prices = yaml.safe_load(PRICES_FILE.read_text(encoding="utf-8"))
    if model not in all_prices:
        raise KeyError(f"No price for model '{model}' in {PRICES_FILE}. Add it before calling.")
    return all_prices[model]


def _token_cost_usd(tokens, usd_per_million):
    """Price a number of tokens. Prices are quoted per one million tokens."""
    return tokens / 1_000_000 * usd_per_million


def _split_cost_usd(input_tokens, thinking_tokens, visible_tokens, prices):
    """Apply the cost formula from the lesson, keeping its parts separate.

    Thinking and visible output are both charged at the output price.
    """
    output_price = prices["output_usd_per_million"]
    return {
        "input_cost_usd": _token_cost_usd(input_tokens, prices["input_usd_per_million"]),
        "thinking_cost_usd": _token_cost_usd(thinking_tokens, output_price),
        "visible_output_cost_usd": _token_cost_usd(visible_tokens, output_price),
    }


def _cache_file(prompt, model, sample, max_output_tokens):
    """Return the file where the answer to exactly this call is kept.

    The file name is a hash of the call: a short fingerprint that is the same
    for the same input and different as soon as any part of the input changes.
    """
    return _file_for_key(_cache_key(prompt, model, sample, max_output_tokens))


def _file_for_key(key):
    """Turn a cache key into the path of its cache file."""
    # sort_keys gives the same text every time, whatever order the dict is in.
    key_as_text = json.dumps(key, sort_keys=True)
    fingerprint = hashlib.sha256(key_as_text.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{fingerprint}.json"


def _cache_key(prompt, model, sample, max_output_tokens):
    """List the four things that make two calls 'the same call'."""
    return {
        "model": model,
        "prompt": prompt,
        "max_output_tokens": max_output_tokens,
        "sample": sample,
    }


def _count_cache_file(text, model):
    """Return the file where the token count of exactly this text is kept."""
    return _file_for_key(_count_cache_key(text, model))


def _count_cache_key(text, model):
    """List what makes two counts 'the same count'.

    The "kind" entry appears in no answer key, so a count and an answer for the
    same text can never end up in the same file.
    """
    return {"kind": "count_tokens", "model": model, "text": text}


def _write_count_to_cache(cache_file, text, model, total_tokens):
    """Save a new count, together with the text that was counted."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    content = {"key": _count_cache_key(text, model), "total_tokens": total_tokens}
    cache_file.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_from_cache(cache_file):
    """Load a saved answer and mark it as coming from the cache."""
    saved = json.loads(cache_file.read_text(encoding="utf-8"))
    answer = ModelAnswer(**saved["answer"])
    answer.from_cache = True
    return answer


def _write_to_cache(cache_file, prompt, model, sample, max_output_tokens, answer):
    """Save a new answer, together with the call that produced it."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # The readable key is stored too, so a cache file can be opened and understood.
    content = {
        "key": _cache_key(prompt, model, sample, max_output_tokens),
        "answer": asdict(answer),
    }
    cache_file.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")


def _estimate_input_tokens(prompt):
    """Guess, without calling anyone, how many tokens a prompt will be."""
    return len(prompt) // CHARACTERS_PER_TOKEN + 1


def _check_budget(prompt, max_output_tokens, prices, budget_usd):
    """Stop before a call whose worst case would pass the budget limit.

    The worst case is the estimated input plus an answer that uses every
    allowed output token.
    """
    estimated_input_tokens = _estimate_input_tokens(prompt)
    worst_case_parts = _split_cost_usd(estimated_input_tokens, 0, max_output_tokens, prices)
    worst_case_usd = sum(worst_case_parts.values())
    if spent_usd + worst_case_usd > budget_usd:
        raise BudgetExceededError(
            f"Budget stop: this run has spent {spent_usd:.6f} USD and the next call "
            f"could cost up to {worst_case_usd:.6f} USD, which would pass the limit "
            f"of {budget_usd:.6f} USD. The call was not sent."
        )


def _get_new_answer(prompt, model, max_output_tokens, prices):
    """Make a real call and turn the reply into a ModelAnswer."""
    started = time.perf_counter()
    response = _with_retries(_send_to_gemini, prompt, model, max_output_tokens)
    # Waits between retries are included: this is how long we really waited.
    seconds = time.perf_counter() - started

    usage = response.usage_metadata
    usage_warning = _check_usage(usage)
    if usage_warning:
        print(usage_warning)

    input_tokens, output_tokens, thinking_tokens = _count_tokens(usage)
    visible_tokens = output_tokens - thinking_tokens
    cost_parts = _split_cost_usd(input_tokens, thinking_tokens, visible_tokens, prices)
    return ModelAnswer(
        # The reply has no text when the model wrote nothing visible.
        text=response.text or "",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        thinking_tokens=thinking_tokens,
        **cost_parts,
        cost_usd=sum(cost_parts.values()),
        seconds=seconds,
        from_cache=False,
        usage_warning=usage_warning,
    )


def _check_usage(usage):
    """Return a warning if the SDK's token counts are incomplete or do not add up.

    The expected rule is: total = prompt + candidates (the visible answer) +
    thoughts (the thinking). An empty string means the rule holds.

    One gap is accepted: only the thoughts count is missing and the total is
    prompt + candidates. The total then shows that there was no thinking.
    """
    parts = {
        "prompt_token_count": usage.prompt_token_count,
        "candidates_token_count": usage.candidates_token_count,
        "thoughts_token_count": usage.thoughts_token_count,
    }
    total = usage.total_token_count
    missing = [name for name, count in parts.items() if count is None]
    if total is None:
        missing.append("total_token_count")

    # A missing count adds nothing, so the total can still be compared.
    counted = sum(count or 0 for count in parts.values())
    nothing_unexplained = missing in ([], ["thoughts_token_count"])
    if nothing_unexplained and total == counted:
        return ""

    if missing:
        problem = f"missing: {', '.join(missing)}"
    else:
        problem = f"total is {total} but the parts add up to {sum(parts.values())}"
    raw_numbers = ", ".join(f"{name}={count}" for name, count in parts.items())
    return (
        f"WARNING: token usage check failed ({problem}). "
        f"Raw usage: {raw_numbers}, total_token_count={total}. "
        "A missing count is priced as 0 here, so the tokens and cost of this call may be wrong."
    )


def _count_tokens(usage):
    """Turn the usage numbers of the SDK into input, output and thinking tokens.

    The SDK documents the total as prompt + candidates + thoughts (+ tool
    results, which we do not use). So `candidates_token_count` is the visible
    answer only, and thinking is a separate number. Adding the two gives the
    billed output, with thinking counted exactly once.
    """
    # A count is None when the SDK did not report it. It is counted as 0 to have
    # a number to work with; _check_usage has warned if that could be wrong.
    input_tokens = usage.prompt_token_count or 0
    visible_tokens = usage.candidates_token_count or 0
    thinking_tokens = usage.thoughts_token_count or 0
    output_tokens = visible_tokens + thinking_tokens
    return input_tokens, output_tokens, thinking_tokens


def _with_retries(call, *arguments):
    """Run a network call, trying again after a rate limit or temporary server error.

    `call` is the function to run and `arguments` are what it is given.
    """
    for wait_seconds in RETRY_WAITS_SECONDS:
        try:
            return call(*arguments)
        except errors.APIError as error:
            # Any other error is a real problem that a retry will not fix.
            if error.code not in TEMPORARY_ERROR_CODES:
                raise
            print(f"Temporary error {error.code}. Trying again in {wait_seconds} seconds.")
            time.sleep(wait_seconds)
    # Last try. If it fails too, the error reaches the caller unchanged.
    return call(*arguments)


def _create_client():
    """Open a connection to Gemini with the key from .env."""
    load_dotenv(REPO_ROOT / ".env")
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and paste your key there.")
    return genai.Client(api_key=api_key)


def _send_to_gemini(prompt, model, max_output_tokens):
    """Make one network call to Gemini that asks for an answer."""
    client = _create_client()
    # No temperature, top_p or top_k: current Gemini models ignore them.
    config = types.GenerateContentConfig(max_output_tokens=max_output_tokens)
    return client.models.generate_content(model=model, contents=prompt, config=config)


def _count_with_gemini(text, model):
    """Make one network call to Gemini that only counts the tokens of a text."""
    client = _create_client()
    response = client.models.count_tokens(model=model, contents=text)
    # Saving a missing count would put a wrong number in the cache for good.
    if response.total_tokens is None:
        raise RuntimeError(f"Gemini returned no token count for model '{model}'.")
    return response.total_tokens


def _write_log_line(prompt, model, sample, max_output_tokens, answer, added_to_spending_usd):
    """Append one line of JSON for this call to the log file.

    Cached calls are logged as well, so the log shows everything an experiment
    asked for, and `added_to_spending_usd` shows what was really paid.
    """
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model,
        "sample": sample,
        "max_output_tokens": max_output_tokens,
        "prompt": prompt,
        "answer": asdict(answer),
        "added_to_spending_usd": added_to_spending_usd,
        "spent_usd_this_run": spent_usd,
    }
    with LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(json.dumps(line, ensure_ascii=False) + "\n")
