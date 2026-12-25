"""M1 part 2: how much do answers vary when we ask the same question again?

Asks two questions many times, to a small local model at several temperatures
and to Gemini as it is, and counts the different answers.

Run from the repository root:
    uv run python modules/m01_llm_behaviour/part2_sampling/run.py
"""

import csv
import string
import unicodedata
from collections import Counter
from pathlib import Path

import matplotlib

# "Agg" draws straight into a file, so no window has to open.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml

from lore import llm

MODULE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = MODULE_DIR / "config.yaml"
RESULTS_DIR = MODULE_DIR / "results"


def load_yaml(yaml_file):
    """Read a YAML file into a Python dictionary."""
    return yaml.safe_load(yaml_file.read_text(encoding="utf-8"))


def is_edge_character(character):
    """Say whether a character is a space or a punctuation mark."""
    # Unicode groups whose name starts with "P" are punctuation, which covers
    # curly quotes too. string.punctuation adds marks such as ` and ~.
    is_punctuation = unicodedata.category(character).startswith("P") or character in string.punctuation
    return character.isspace() or is_punctuation


def clean_answer(answer):
    """Lower-case an answer and remove spaces and punctuation at both ends."""
    cleaned = answer.lower()
    while cleaned and is_edge_character(cleaned[0]):
        cleaned = cleaned[1:]
    while cleaned and is_edge_character(cleaned[-1]):
        cleaned = cleaned[:-1]
    return cleaned


def make_answer_row(model, question_name, temperature, sample, answer, output_tokens):
    """Put one answer and the call that produced it into one row."""
    return {
        "model": model,
        "question": question_name,
        "temperature": temperature,
        "sample": sample,
        "raw_answer": answer,
        "cleaned_answer": clean_answer(answer),
        "output_tokens": output_tokens,
    }


def ask_local_model(config):
    """Ask every question at every temperature, several times each."""
    model = config["local_model"]
    limit = config["max_output_tokens"]
    rows = []
    for question_name, question in config["questions"].items():
        for temperature in config["temperatures"]:
            for sample in range(1, config["samples_per_setting"] + 1):
                answer = llm.ask_local(question, model, temperature, sample, limit)
                tokens = llm.local_output_tokens(question, model, temperature, sample, limit)
                rows.append(make_answer_row(model, question_name, temperature, sample, answer, tokens))
    return rows


def ask_gemini(config):
    """Ask Gemini every question several times. There is no temperature to set."""
    model = config["gemini_model"]
    rows = []
    new_calls = 0
    for question_name, question in config["questions"].items():
        for sample in range(1, config["samples_per_setting"] + 1):
            answer = llm.ask(
                question,
                model=model,
                sample=sample,
                max_output_tokens=config["max_output_tokens"],
                budget_usd=config["gemini_budget_usd"],
            )
            if not answer.from_cache:
                new_calls = new_calls + 1
            rows.append(make_answer_row(model, question_name, "", sample, answer.text, answer.output_tokens))
    return rows, new_calls


def count_variety(answers):
    """Count the different answers and find the most common one."""
    counts = Counter(answers)
    most_common_answer, most_common_count = counts.most_common(1)[0]
    return {
        "different_answers": len(counts),
        "most_common_answer": most_common_answer,
        "most_common_count": most_common_count,
    }


def make_variety_rows(answer_rows):
    """Make one row per setting: model, question and temperature."""
    answers_by_setting = {}
    for row in answer_rows:
        setting = (row["model"], row["question"], row["temperature"])
        answers_by_setting.setdefault(setting, []).append(row["cleaned_answer"])

    variety_rows = []
    for (model, question_name, temperature), answers in answers_by_setting.items():
        variety_rows.append(
            {"model": model, "question": question_name, "temperature": temperature, **count_variety(answers)}
        )
    return variety_rows


def print_table(variety_rows):
    """Print one line per setting, in columns that line up."""
    header = f"{'model':<24}{'question':<10}{'temp':>5}{'different':>11}{'count':>7}  most common answer"
    print(header)
    print("-" * len(header))
    for row in variety_rows:
        temperature = "-" if row["temperature"] == "" else row["temperature"]
        # repr shows a line break as \n, so every setting stays on one line.
        print(
            f"{row['model']:<24}{row['question']:<10}{temperature:>5}"
            f"{row['different_answers']:>11}{row['most_common_count']:>7}  {row['most_common_answer']!r}"
        )


def print_problem_answers(answer_rows, max_output_tokens):
    """Say how many answers were empty or used every allowed token, per model."""
    print()
    for model in dict.fromkeys(row["model"] for row in answer_rows):
        rows = [row for row in answer_rows if row["model"] == model]
        empty = sum(1 for row in rows if not row["raw_answer"].strip())
        at_limit = sum(1 for row in rows if row["output_tokens"] >= max_output_tokens)
        print(f"{model}: {empty} empty answers, {at_limit} used all {max_output_tokens} tokens (of {len(rows)})")


def save_csv(rows, columns, csv_file):
    """Save the chosen columns of a list of rows as a CSV file."""
    with csv_file.open("w", newline="", encoding="utf-8") as file:
        # "ignore" leaves out the keys that are not in the chosen columns.
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def label_variety_axis(axes, samples):
    """Give both charts the same y-axis, from no answers to all different."""
    axes.set_ylim(0, samples)
    axes.set_yticks(range(0, samples + 1, max(1, samples // 10)))
    axes.set_ylabel(f"Different answers in {samples} runs (count)")
    axes.spines[["top", "right"]].set_visible(False)


def draw_temperature_chart(variety_rows, config, chart_file):
    """Draw the local model: one line per question over temperature."""
    figure, axes = plt.subplots(figsize=(7, 4.5))
    # Different markers and sizes keep both visible where the lines overlap.
    styles = [("o", "-", 9, "#257de0"), ("s", "--", 6, "#f47230")]
    for question_name, style in zip(config["questions"], styles):
        marker, line, size, color = style
        rows = [
            row for row in variety_rows
            if row["model"] == config["local_model"] and row["question"] == question_name
        ]
        axes.plot(
            [row["temperature"] for row in rows],
            [row["different_answers"] for row in rows],
            marker=marker, linestyle=line, markersize=size, color=color,
            label=f"{question_name} question", clip_on=False,
        )
    axes.set_title(f"Different answers by temperature\n{config['local_model']}, one set of seeds")
    axes.set_xlabel("Temperature (no unit)")
    label_variety_axis(axes, config["samples_per_setting"])
    axes.legend(frameon=False)

    figure.tight_layout()
    figure.savefig(chart_file, dpi=150)
    plt.close(figure)


def draw_gemini_chart(variety_rows, config, chart_file):
    """Draw Gemini: one bar per question."""
    rows = [row for row in variety_rows if row["model"] == config["gemini_model"]]

    figure, axes = plt.subplots(figsize=(6, 4.5))
    bars = axes.bar(
        [row["question"] for row in rows],
        [row["different_answers"] for row in rows],
        width=0.5, color="#257de0",
    )
    axes.bar_label(bars, padding=3)
    axes.set_title(f"Different answers without a temperature setting\n{config['gemini_model']}")
    axes.set_xlabel("Question")
    label_variety_axis(axes, config["samples_per_setting"])

    figure.tight_layout()
    figure.savefig(chart_file, dpi=150)
    plt.close(figure)


def main():
    """Ask everything, then write the tables, the summary and the charts."""
    config = load_yaml(CONFIG_FILE)

    # The local calls go first: if Ollama is not running, nothing is paid yet.
    local_rows = ask_local_model(config)
    gemini_rows, new_gemini_calls = ask_gemini(config)
    answer_rows = local_rows + gemini_rows
    variety_rows = make_variety_rows(answer_rows)

    print_table(variety_rows)
    print_problem_answers(answer_rows, config["max_output_tokens"])
    print()
    print(f"New local calls in this run: {llm.new_local_calls} of {len(local_rows)}")
    print(f"New Gemini calls in this run: {new_gemini_calls} of {len(gemini_rows)}")
    print(f"Spent in this run: {llm.spent_usd:.6f} USD (budget limit {config['gemini_budget_usd']:.2f} USD)")

    RESULTS_DIR.mkdir(exist_ok=True)
    answer_columns = ["model", "question", "temperature", "sample", "raw_answer", "cleaned_answer"]
    save_csv(answer_rows, answer_columns, RESULTS_DIR / "answers.csv")
    save_csv(variety_rows, list(variety_rows[0].keys()), RESULTS_DIR / "variety.csv")
    draw_temperature_chart(variety_rows, config, RESULTS_DIR / "variety_by_temperature.png")
    draw_gemini_chart(variety_rows, config, RESULTS_DIR / "variety_gemini.png")
    print(f"Saved the tables and charts in {RESULTS_DIR}")


if __name__ == "__main__":
    main()
