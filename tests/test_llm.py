"""Tests for lore/llm.py. They use a fake model, so nothing is sent or paid."""

import json
from types import SimpleNamespace

import pytest

from lore import llm

# Round prices keep the expected numbers easy to check by hand.
FAKE_PRICES = """
fake-model:
  input_usd_per_million: 1.00
  output_usd_per_million: 10.00
"""


class FakeModel:
    """Stands in for Gemini: remembers each prompt and replies with fixed numbers."""

    def __init__(self):
        self.prompts_received = []
        self.texts_counted = []
        self.local_options = []
        # A test can change these to imitate a strange reply.
        self.candidates_token_count = 200  # the visible answer
        self.thoughts_token_count = 300  # the hidden thinking
        self.total_token_count = 1500  # 1000 + 200 + 300

    def send(self, prompt, model, max_output_tokens):
        """Reply in the same shape as the real SDK response."""
        self.prompts_received.append(prompt)
        usage = SimpleNamespace(
            prompt_token_count=1000,
            candidates_token_count=self.candidates_token_count,
            thoughts_token_count=self.thoughts_token_count,
            total_token_count=self.total_token_count,
        )
        return SimpleNamespace(text="A fake answer.", usage_metadata=usage)


    def count(self, text, model):
        """Pretend to count tokens: always 7."""
        self.texts_counted.append(text)
        return 7


    def generate_locally(self, prompt, model, options):
        """Reply in the same shape as Ollama."""
        self.local_options.append(options)
        return {"response": "A local answer.", "eval_count": 4}


@pytest.fixture
def fake_model(tmp_path, monkeypatch):
    """Point llm.py at a fake model and at temporary files, and reset spending."""
    prices_file = tmp_path / "prices.yaml"
    prices_file.write_text(FAKE_PRICES, encoding="utf-8")

    model = FakeModel()
    monkeypatch.setattr(llm, "_send_to_gemini", model.send)
    monkeypatch.setattr(llm, "_count_with_gemini", model.count)
    monkeypatch.setattr(llm, "new_count_calls", 0)
    monkeypatch.setattr(llm, "_send_to_ollama", model.generate_locally)
    monkeypatch.setattr(llm, "new_local_calls", 0)
    monkeypatch.setattr(llm, "PRICES_FILE", prices_file)
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(llm, "LOG_FILE", tmp_path / "calls.jsonl")
    monkeypatch.setattr(llm, "spent_usd", 0.0)
    return model


def test_cost_counts_thinking_tokens_once(fake_model):
    answer = llm.ask("question", "fake-model", budget_usd=1.00)

    assert answer.input_tokens == 1000
    assert answer.thinking_tokens == 300
    # Billed output is visible plus thinking: 200 + 300.
    assert answer.output_tokens == 500
    # 1000 / 1,000,000 * 1.00  +  500 / 1,000,000 * 10.00  =  0.001 + 0.005
    assert answer.cost_usd == pytest.approx(0.006)
    assert answer.input_cost_usd == pytest.approx(0.001)
    assert answer.thinking_cost_usd == pytest.approx(0.003)
    assert answer.visible_output_cost_usd == pytest.approx(0.002)


def test_second_identical_call_comes_from_cache_and_costs_nothing(fake_model):
    first = llm.ask("question", "fake-model", budget_usd=1.00)
    second = llm.ask("question", "fake-model", budget_usd=1.00)

    assert first.from_cache is False
    assert second.from_cache is True
    assert second.text == first.text
    assert len(fake_model.prompts_received) == 1
    # Only the first call was paid for.
    assert llm.spent_usd == pytest.approx(0.006)

    # Both calls are in the log, and the cached one is marked and adds nothing.
    log_lines = [json.loads(line) for line in llm.LOG_FILE.read_text(encoding="utf-8").splitlines()]
    assert len(log_lines) == 2
    assert log_lines[1]["answer"]["from_cache"] is True
    assert log_lines[1]["added_to_spending_usd"] == 0.0


def test_other_sample_number_is_a_new_call(fake_model):
    llm.ask("question", "fake-model", sample=1, budget_usd=1.00)
    second = llm.ask("question", "fake-model", sample=2, budget_usd=1.00)

    assert second.from_cache is False
    assert len(fake_model.prompts_received) == 2


def test_budget_limit_stops_a_call_before_it_is_sent(fake_model):
    # Worst case of this call: 1000 output tokens at 10.00 USD per million is
    # 0.01 USD, ten times the limit below.
    with pytest.raises(llm.BudgetExceededError):
        llm.ask("question", "fake-model", max_output_tokens=1000, budget_usd=0.001)

    assert fake_model.prompts_received == []
    assert llm.spent_usd == 0.0


def test_matching_usage_gives_no_warning(fake_model, capsys):
    answer = llm.ask("question", "fake-model", budget_usd=1.00)

    assert answer.usage_warning == ""
    assert "WARNING" not in capsys.readouterr().out


def test_total_that_does_not_add_up_gives_a_warning(fake_model, capsys):
    fake_model.total_token_count = 1600

    answer = llm.ask("question", "fake-model", budget_usd=1.00)

    printed = capsys.readouterr().out
    assert "total is 1600 but the parts add up to 1500" in printed
    assert "thoughts_token_count=300" in printed
    assert answer.usage_warning in printed


def test_missing_thoughts_with_matching_total_means_no_thinking(fake_model, capsys):
    # The total is exactly 1000 + 200, so nothing is left over for thinking.
    fake_model.thoughts_token_count = None
    fake_model.total_token_count = 1200

    answer = llm.ask("question", "fake-model", budget_usd=1.00)

    assert answer.thinking_tokens == 0
    assert answer.output_tokens == 200
    assert answer.usage_warning == ""
    assert "WARNING" not in capsys.readouterr().out


def test_missing_thoughts_with_other_total_gives_a_warning(fake_model, capsys):
    # 300 tokens of the total are unexplained: they may be thinking we did not price.
    fake_model.thoughts_token_count = None
    fake_model.total_token_count = 1500

    answer = llm.ask("question", "fake-model", budget_usd=1.00)

    printed = capsys.readouterr().out
    assert "missing: thoughts_token_count" in printed
    assert "thoughts_token_count=None" in printed
    assert answer.usage_warning in printed


def test_other_missing_field_gives_a_warning(fake_model, capsys):
    # The total matches 1000 + 300, so only the missing field can raise the warning.
    fake_model.candidates_token_count = None
    fake_model.total_token_count = 1300

    llm.ask("question", "fake-model", budget_usd=1.00)

    assert "missing: candidates_token_count" in capsys.readouterr().out


def test_two_missing_fields_give_a_warning(fake_model, capsys):
    fake_model.candidates_token_count = None
    fake_model.thoughts_token_count = None
    fake_model.total_token_count = 1000

    llm.ask("question", "fake-model", budget_usd=1.00)

    printed = capsys.readouterr().out
    assert "missing: candidates_token_count, thoughts_token_count" in printed


def test_missing_total_gives_a_warning(fake_model, capsys):
    fake_model.thoughts_token_count = None
    fake_model.total_token_count = None

    llm.ask("question", "fake-model", budget_usd=1.00)

    printed = capsys.readouterr().out
    assert "missing: thoughts_token_count, total_token_count" in printed


def test_second_count_of_the_same_text_comes_from_cache(fake_model):
    first = llm.count_tokens("some text", "fake-model")
    second = llm.count_tokens("some text", "fake-model")

    assert first == second == 7
    assert len(fake_model.texts_counted) == 1
    assert llm.new_count_calls == 1


def test_count_and_answer_for_the_same_text_do_not_mix(fake_model):
    answer = llm.ask("some text", "fake-model", budget_usd=1.00)
    count = llm.count_tokens("some text", "fake-model")

    assert count == 7
    assert answer.text == "A fake answer."
    assert len(fake_model.prompts_received) == 1
    assert len(fake_model.texts_counted) == 1
    assert len(list(llm.CACHE_DIR.iterdir())) == 2


def test_same_local_call_uses_cache_and_other_temperature_does_not(fake_model):
    first = llm.ask_local("question", "local-model", temperature=0.7)
    second = llm.ask_local("question", "local-model", temperature=0.7)

    assert first == second == "A local answer."
    assert llm.new_local_calls == 1

    llm.ask_local("question", "local-model", temperature=1.0)
    assert llm.new_local_calls == 2


def test_local_call_sends_seed_and_switches_other_settings_off(fake_model):
    llm.ask_local("question", "local-model", temperature=0.3, sample=5, max_output_tokens=64)

    options = fake_model.local_options[0]
    assert options["seed"] == 5
    assert options["temperature"] == 0.3
    assert options["num_predict"] == 64
    assert options["top_k"] == 0
    assert options["repeat_penalty"] == 1.0


def test_local_answer_does_not_share_cache_with_gemini(fake_model):
    llm.ask("question", "fake-model", budget_usd=1.00)
    llm.count_tokens("question", "fake-model")
    local = llm.ask_local("question", "fake-model", temperature=0)

    assert local == "A local answer."
    assert len(list(llm.CACHE_DIR.iterdir())) == 3
