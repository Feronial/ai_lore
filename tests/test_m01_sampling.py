"""Tests for the helpers of M1 part 2. Nothing is sent to a model."""

import runpy
from pathlib import Path

RUN_FILE = Path(__file__).resolve().parent.parent / "modules" / "m01_llm_behaviour" / "part2_sampling" / "run.py"

# run.py is a script, not part of a package, so it is loaded from its path.
run = runpy.run_path(str(RUN_FILE))


def test_cleaning_makes_two_spellings_of_an_answer_equal():
    assert run["clean_answer"]("Ankara.") == run["clean_answer"](" ankara") == "ankara"
    assert run["clean_answer"]("**“Bean There”**\n") == "bean there"


def test_different_answers_are_counted():
    variety = run["count_variety"](["ankara", "istanbul", "ankara", "izmir", "ankara"])

    assert variety == {"different_answers": 3, "most_common_answer": "ankara", "most_common_count": 3}
