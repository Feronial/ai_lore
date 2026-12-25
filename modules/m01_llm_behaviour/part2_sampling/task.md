# M1, part 2 task: how much do answers vary?

Read `CLAUDE.md` and `lesson.md` first. Work on branch `m01-part2-sampling`.

## Goal

Ask two questions many times at different temperatures and count the different answers.

## Before you start

The open model runs in Ollama, a program that runs models on the local computer. Check whether it is installed. If not, tell the learner how to install it from ollama.com and wait. The model `qwen3.5:0.8b` is about 1 GB: say so and wait for a yes before downloading it.

## Build

### 1. `lore/llm.py`: add `ask_local(prompt, model, temperature, sample=1, max_output_tokens=...)`

- Calls `http://localhost:11434/api/generate` with `stream` and `think` set to false.
- Returns the answer text. It costs nothing, so there is no budget check.
- Use only what is installed or in the standard library. Ask before adding a dependency.
- Set `top_k` to 0, `top_p` to 1, `min_p` to 0, and every repeat, presence and frequency penalty to its "off" value. The model ships with its own defaults for some of these, and they would blur the effect of temperature. Check the names and "off" values in the Ollama documentation.
- Use the sample number as the `seed`, so the experiment can be repeated.
- Cache by model, prompt, temperature, sample and `max_output_tokens`. Local answers must never share a cache entry with Gemini answers or counts.
- If Ollama is not running, stop with a message that says what to do.

### 2. `config.yaml`

- Local model `qwen3.5:0.8b` and Gemini model `gemini-3.5-flash-lite`.
- Temperatures 0, 0.3, 0.7, 1.0, 1.5. Samples per setting: 20. Maximum output tokens: 64. Gemini budget: 0.02 USD.
- Questions:
  - fact: "What is the capital of Turkey? Answer with the city name only."
  - open: "Suggest a name for a coffee shop. Answer with the name only."

### 3. `run.py`

1. Local model: 2 questions x 5 temperatures x 20 samples = 200 calls.
2. Gemini: 2 questions x 20 samples = 40 calls through `ask`.
3. Before comparing, put answers in lower case and remove spaces and punctuation at both ends.
4. Save every answer to `results/answers.csv`: model, question, temperature (empty for Gemini), sample, raw answer, cleaned answer.
5. Save `results/variety.csv`: for each setting, the number of different answers and the most common answer with its count.
6. Print that table. Also print how many answers were empty or used all 64 tokens, if any.

### 4. Charts

- `results/variety_by_temperature.png`: local model, one line per question. x-axis: temperature. y-axis: number of different answers in 20 runs, from 0 to 20.
- `results/variety_gemini.png`: two bars. x-axis: question. y-axis: number of different answers in 20 runs, from 0 to 20.

### 5. Tests

With fake models and no network:

- the same local call twice uses the cache, and another temperature is a new call;
- cleaning treats "Ankara." and " ankara" as the same answer;
- different answers are counted correctly;
- all earlier tests still pass.

## Not in this task

No scoring of answer quality, no top-p experiment, no other models.

## Done when

- [ ] `uv run pytest` passes.
- [ ] `prediction.md` was filled in and committed before the first real run.
- [ ] `run.py` saves both tables and both charts.
- [ ] A second run makes no new calls and leaves the result files unchanged.
- [ ] The pull request contains the walkthrough described in `CLAUDE.md`.
