# M1, part 1 task: count tokens in two languages

Read `CLAUDE.md` and `lesson.md` first. Work on branch `m01-llm-behaviour`.

## Goal

Measure how many tokens the same text needs in Turkish and in English, and show that the choice of measure changes the result.

## Build

### 1. `lore/llm.py`: add `count_tokens(text, model)`

- Returns the number of tokens as an integer, using the counting call of the Gemini SDK (`client.models.count_tokens`).
- Counting is free of charge, so there is no budget check. Say so in the docstring.
- Reuse the existing cache folder and the existing retry behaviour. A count and an answer for the same text must never share a cache entry.
- Keep `ask` working exactly as before.

### 2. `config.yaml`

Model name and the path to `data/parallel/udhr.csv`.

### 3. `run.py`

1. Read the 30 articles.
2. Count the tokens of each article in both languages.
3. Save `results/tokens.csv`: article, tokens, words and characters in each language, and the ratio Turkish / English tokens.
4. Print the totals for each language, the ratio for the whole text, the ratio per 100 words, and the lowest, middle (median) and highest ratio among the articles.

A word is anything separated by spaces.

### 4. Charts

- `results/tokens_by_article.png`: one point per article. x-axis: English tokens. y-axis: Turkish tokens. Same scale on both axes, with a diagonal line labelled "same number of tokens".
- `results/ratio_by_measure.png`: two bars. x-axis: way of measuring ("same text", "per 100 words"). y-axis: Turkish tokens divided by English tokens. Add a horizontal line at 1, labelled "no difference".

### 5. Tests

With a fake model and no network:

- a second count of the same text comes from the cache;
- a count and an answer for the same text do not mix;
- words are counted correctly when a text has several lines;
- all earlier tests still pass.

## Not in this task

No temperature, no repeated answers, no second model. They belong to part 2.

## Done when

- [ ] `uv run pytest` passes.
- [ ] `prediction.md` was filled in and committed before the first real run.
- [ ] `run.py` makes 60 counting calls, costs 0 USD, and saves the table and both charts.
- [ ] A second run makes no new calls and leaves the result files unchanged.
- [ ] The pull request contains the walkthrough described in `CLAUDE.md`.
