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

    def send(self, prompt, model, max_output_tokens):
        """Reply in the same shape as the real SDK response."""
        self.prompts_received.append(prompt)
        usage = SimpleNamespace(
            prompt_token_count=1000,
            candidates_token_count=200,  # the visible answer
            thoughts_token_count=300,  # the hidden thinking
        )
        return SimpleNamespace(text="A fake answer.", usage_metadata=usage)


@pytest.fixture
def fake_model(tmp_path, monkeypatch):
    """Point llm.py at a fake model and at temporary files, and reset spending."""
    prices_file = tmp_path / "prices.yaml"
    prices_file.write_text(FAKE_PRICES, encoding="utf-8")

    model = FakeModel()
    monkeypatch.setattr(llm, "_send_to_gemini", model.send)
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
