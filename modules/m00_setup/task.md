# M0 task: one door for all model calls

Read `CLAUDE.md` and `lesson.md` first. Work on branch `m00-setup`.

## Goal

A single function sends a prompt to a model and returns the answer with its token counts, cost and duration. A short experiment uses it and draws one chart.

## Build

### 1. Project setup

- `pyproject.toml` managed with `uv`, on Python 3.12 or newer.
- Dependencies: `google-genai`, `python-dotenv`, `pyyaml`, `matplotlib`, and `pytest` for development. Ask before adding any other.

### 2. `lore/prices.yaml`

- USD per one million tokens for each model, with the source link and the date checked.
- Start with `gemini-3.5-flash-lite`: input 0.30, output 2.50 (checked 2026-12-22, https://aistudio.google.com/docs/pricing). Confirm these on the page first and tell the learner if they changed.

### 3. `lore/llm.py`

One public function, `ask(prompt, model, sample=1, max_output_tokens=...)`, returning a small dataclass with: answer text, input tokens, output tokens, thinking tokens, cost in USD, seconds, and whether it came from the cache.

- **Output count:** thinking tokens are billed as output. Check in the SDK documentation which usage fields hold them, and count them exactly once.
- **Cost:** always the paid list price, even on the free tier, so experiments stay comparable.
- **Cache:** files under `.cache/`. The key covers model, prompt, `max_output_tokens` and `sample`.
- **Log:** one JSON line per call in `data/logs/calls.jsonl`, cached calls included and marked. A cached call adds zero to spending.
- **Budget:** a limit in USD for each run. Before a call, add its worst case (estimated input plus the full `max_output_tokens`) to what was spent. If the total passes the limit, stop with a clear message.
- **Errors:** retry a rate limit or temporary server error up to three times with growing waits. Show any other error unchanged.
- **Sampling settings:** do not send `temperature`, `top_p` or `top_k`. Current Gemini models ignore them.

### 4. `modules/m00_setup/config.yaml`

Model name, budget limit (0.05 USD), maximum output tokens, the question, and the three requested lengths.

Question: "What is a public tender?"

### 5. `modules/m00_setup/run.py`

1. Ask the question three times: answer in one word, one sentence, one paragraph.
2. Print a table: requested length, input tokens, thinking tokens, visible output tokens, cost, seconds, cached or not.
3. Save the table to `results/calls.csv`.
4. Draw `results/cost_by_length.png`. x-axis: requested answer length. y-axis: cost in USD, stacked into input, thinking and visible output.

### 6. Tests

In `tests/test_llm.py`, with a fake model and no network:

- the cost formula gives the right number, with thinking tokens counted once;
- a second identical call comes from the cache and costs nothing;
- the same prompt with another `sample` number is a new call;
- the budget limit stops a call before it is sent.

## Not in this task

No RAG, no second provider, no async calls, no command-line options, no web interface.

## Done when

- [ ] `uv run pytest` passes.
- [ ] `prediction.md` was filled in by the learner before the first real run.
- [ ] `uv run python modules/m00_setup/run.py` prints the table and saves the chart.
- [ ] A second run makes no new calls and spends 0 USD.
- [ ] `git status` shows no key, cache or log file.
- [ ] The pull request contains the walkthrough described in `CLAUDE.md`.
