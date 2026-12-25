"""Tests for the helpers of M1 part 1. Nothing is sent to a model."""

import runpy
from pathlib import Path

RUN_FILE = Path(__file__).resolve().parent.parent / "modules" / "m01_llm_behaviour" / "part1_tokens" / "run.py"


def test_words_are_counted_across_several_lines():
    # run.py is a script, not part of a package, so it is loaded from its path.
    count_words = runpy.run_path(str(RUN_FILE))["count_words"]

    assert count_words("one two\nthree\n\n  four   five ") == 5
