"""M0 experiment: what does an answer cost when we ask for a longer one?

Asks one question three times, each time requesting a different answer
length. Prints a table, saves it as CSV and draws one chart.

Run from the repository root:  uv run python modules/m00_setup/run.py
"""

import csv
from pathlib import Path

import matplotlib

# "Agg" draws straight into a file, so no window has to open.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml

from lore.llm import ask

MODULE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = MODULE_DIR / "config.yaml"
RESULTS_DIR = MODULE_DIR / "results"
PRICES_FILE = MODULE_DIR.parent.parent / "lore" / "prices.yaml"


def load_yaml(yaml_file):
    """Read a YAML file into a Python dictionary."""
    return yaml.safe_load(yaml_file.read_text(encoding="utf-8"))


def build_prompt(question, requested_length):
    """Put the question and the requested answer length into one prompt."""
    return f"{question} Answer in {requested_length}."


def make_row(requested_length, answer, prices):
    """Turn one answer into one row of the results table.

    The cost is split into three parts for the chart. Thinking and visible
    output are both priced as output, because that is how they are billed.
    """
    visible_output_tokens = answer.output_tokens - answer.thinking_tokens
    input_price = prices["input_usd_per_million"]
    output_price = prices["output_usd_per_million"]
    return {
        "requested_length": requested_length,
        "input_tokens": answer.input_tokens,
        "thinking_tokens": answer.thinking_tokens,
        "visible_output_tokens": visible_output_tokens,
        "cost_usd": answer.cost_usd,
        "seconds": answer.seconds,
        "from_cache": answer.from_cache,
        "input_cost_usd": answer.input_tokens / 1_000_000 * input_price,
        "thinking_cost_usd": answer.thinking_tokens / 1_000_000 * output_price,
        "visible_output_cost_usd": visible_output_tokens / 1_000_000 * output_price,
    }


def print_table(rows):
    """Print one line per call, in columns that line up."""
    header = f"{'requested length':<18}{'input':>7}{'thinking':>10}{'visible':>9}{'cost (USD)':>13}{'seconds':>9}  cached"
    print(header)
    print("-" * len(header))
    for row in rows:
        cached = "yes" if row["from_cache"] else "no"
        print(
            f"{row['requested_length']:<18}"
            f"{row['input_tokens']:>7}"
            f"{row['thinking_tokens']:>10}"
            f"{row['visible_output_tokens']:>9}"
            f"{row['cost_usd']:>13.6f}"
            f"{row['seconds']:>9.2f}"
            f"  {cached}"
        )


def print_spending(rows, budget_usd):
    """Print how many calls were new and what this run really spent."""
    new_rows = [row for row in rows if not row["from_cache"]]
    spent_usd = sum(row["cost_usd"] for row in new_rows)
    print()
    print(f"New calls in this run: {len(new_rows)} of {len(rows)}")
    print(f"Spent in this run: {spent_usd:.6f} USD (budget limit {budget_usd:.2f} USD)")


def save_csv(rows, csv_file):
    """Save the table, and the three cost parts behind the chart, as CSV."""
    with csv_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def draw_chart(rows, model, chart_file):
    """Draw one stacked bar per requested length: input, thinking, visible output."""
    lengths = [row["requested_length"] for row in rows]
    input_costs = [row["input_cost_usd"] for row in rows]
    thinking_costs = [row["thinking_cost_usd"] for row in rows]
    visible_costs = [row["visible_output_cost_usd"] for row in rows]

    # Each part starts where the parts below it end.
    thinking_starts = input_costs
    visible_starts = [a + b for a, b in zip(input_costs, thinking_costs)]

    figure, axes = plt.subplots(figsize=(7, 4.5))
    # No outline around the parts: an outline would cover a part that is only
    # a pixel or two high.
    axes.bar(lengths, input_costs, width=0.5, label="Input tokens", color="#257de0")
    axes.bar(lengths, thinking_costs, width=0.5, bottom=thinking_starts, label="Thinking tokens", color="#f47230")
    axes.bar(lengths, visible_costs, width=0.5, bottom=visible_starts, label="Visible output tokens", color="#00b894")

    # Write the total above each bar, so small bars can still be read.
    for position, row in enumerate(rows):
        axes.annotate(
            f"{row['cost_usd']:.6f}",
            xy=(position, row["cost_usd"]),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
        )

    axes.set_title(f"Cost of one call by requested answer length\n{model}, one call per length")
    axes.set_xlabel("Requested answer length")
    axes.set_ylabel("Cost of the call (USD)")
    axes.legend(title="Cost comes from", frameon=False)
    axes.spines[["top", "right"]].set_visible(False)
    # Leave room above the tallest bar for its label.
    axes.margins(y=0.15)

    figure.tight_layout()
    figure.savefig(chart_file, dpi=150)
    plt.close(figure)


def main():
    """Run the three calls and write the table, the CSV and the chart."""
    config = load_yaml(CONFIG_FILE)
    prices = load_yaml(PRICES_FILE)[config["model"]]

    rows = []
    for requested_length in config["requested_lengths"]:
        answer = ask(
            build_prompt(config["question"], requested_length),
            model=config["model"],
            max_output_tokens=config["max_output_tokens"],
            budget_usd=config["budget_usd"],
        )
        rows.append(make_row(requested_length, answer, prices))

    print_table(rows)
    print_spending(rows, config["budget_usd"])

    RESULTS_DIR.mkdir(exist_ok=True)
    save_csv(rows, RESULTS_DIR / "calls.csv")
    draw_chart(rows, config["model"], RESULTS_DIR / "cost_by_length.png")
    print(f"Saved the table and the chart in {RESULTS_DIR}")


if __name__ == "__main__":
    main()
