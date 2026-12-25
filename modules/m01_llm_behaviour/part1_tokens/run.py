"""M1 part 1: how many tokens does the same text need in Turkish and in English?

Counts the tokens of the same articles in both languages, saves the numbers
as CSV, prints the totals and ratios and draws two charts.

Run from the repository root:
    uv run python modules/m01_llm_behaviour/part1_tokens/run.py
"""

import csv
import statistics
from pathlib import Path

import matplotlib

# "Agg" draws straight into a file, so no window has to open.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml

from lore import llm

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[2]
CONFIG_FILE = MODULE_DIR / "config.yaml"
RESULTS_DIR = MODULE_DIR / "results"


def load_yaml(yaml_file):
    """Read a YAML file into a Python dictionary."""
    return yaml.safe_load(yaml_file.read_text(encoding="utf-8"))


def read_articles(data_file):
    """Read the parallel texts: one dictionary per article."""
    # Opening without newline="" turns Windows line ends into "\n". The text
    # that is counted is then the same on every computer.
    with data_file.open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def count_words(text):
    """Count the words: anything separated by spaces or line breaks."""
    return len(text.split())


def measure_article(article, model):
    """Turn one article into one row of numbers for both languages."""
    turkish_tokens = llm.count_tokens(article["turkish"], model)
    english_tokens = llm.count_tokens(article["english"], model)
    return {
        "article": article["article"],
        "turkish_tokens": turkish_tokens,
        "english_tokens": english_tokens,
        "turkish_words": count_words(article["turkish"]),
        "english_words": count_words(article["english"]),
        "turkish_characters": len(article["turkish"]),
        "english_characters": len(article["english"]),
        "token_ratio": turkish_tokens / english_tokens,
    }


def add_up(rows, column):
    """Add one column over all articles."""
    return sum(row[column] for row in rows)


def tokens_per_100_words(rows, language):
    """Return how many tokens 100 words of one language need on average."""
    return add_up(rows, f"{language}_tokens") / add_up(rows, f"{language}_words") * 100


def summarise(rows):
    """Work out the totals and ratios that are printed and charted."""
    article_ratios = [row["token_ratio"] for row in rows]
    turkish_per_100 = tokens_per_100_words(rows, "turkish")
    english_per_100 = tokens_per_100_words(rows, "english")
    return {
        "turkish_tokens": add_up(rows, "turkish_tokens"),
        "english_tokens": add_up(rows, "english_tokens"),
        "turkish_words": add_up(rows, "turkish_words"),
        "english_words": add_up(rows, "english_words"),
        "turkish_characters": add_up(rows, "turkish_characters"),
        "english_characters": add_up(rows, "english_characters"),
        "turkish_tokens_per_100_words": turkish_per_100,
        "english_tokens_per_100_words": english_per_100,
        "ratio_same_text": add_up(rows, "turkish_tokens") / add_up(rows, "english_tokens"),
        "ratio_per_100_words": turkish_per_100 / english_per_100,
        "lowest_article_ratio": min(article_ratios),
        # The median is the middle value: half of the articles are below it.
        "median_article_ratio": statistics.median(article_ratios),
        "highest_article_ratio": max(article_ratios),
    }


def print_summary(summary):
    """Print the totals for each language and the ratios."""
    print(f"{'totals':<22}{'Turkish':>10}{'English':>10}")
    for name in ["tokens", "words", "characters"]:
        print(f"{name:<22}{summary[f'turkish_{name}']:>10}{summary[f'english_{name}']:>10}")
    print(
        f"{'tokens per 100 words':<22}"
        f"{summary['turkish_tokens_per_100_words']:>10.1f}"
        f"{summary['english_tokens_per_100_words']:>10.1f}"
    )
    print()
    print("Turkish tokens / English tokens")
    print(f"  whole text:          {summary['ratio_same_text']:.3f}")
    print(f"  per 100 words:       {summary['ratio_per_100_words']:.3f}")
    print(f"  lowest article:      {summary['lowest_article_ratio']:.3f}")
    print(f"  median article:      {summary['median_article_ratio']:.3f}")
    print(f"  highest article:     {summary['highest_article_ratio']:.3f}")


def save_csv(rows, csv_file):
    """Save a list of rows as a CSV file."""
    with csv_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def make_ratio_rows(summary):
    """List the two ways of measuring with their ratios, for the bar chart."""
    return [
        {"measure": "same text", "turkish_divided_by_english": summary["ratio_same_text"]},
        {"measure": "per 100 words", "turkish_divided_by_english": summary["ratio_per_100_words"]},
    ]


def draw_article_chart(rows, model, chart_file):
    """Draw one point per article: English tokens against Turkish tokens."""
    english = [row["english_tokens"] for row in rows]
    turkish = [row["turkish_tokens"] for row in rows]
    # Both axes end at the same number, so the diagonal really means "equal".
    axis_end = max(english + turkish) * 1.05

    figure, axes = plt.subplots(figsize=(6, 6))
    axes.plot([0, axis_end], [0, axis_end], color="#888888", linestyle="--", label="same number of tokens")
    axes.scatter(english, turkish, color="#257de0", label="one article")
    axes.set_xlim(0, axis_end)
    axes.set_ylim(0, axis_end)
    axes.set_aspect("equal")
    axes.set_title(f"Tokens needed for the same article\n{model}, {len(rows)} articles")
    axes.set_xlabel("English tokens (count)")
    axes.set_ylabel("Turkish tokens (count)")
    axes.legend(frameon=False, loc="upper left")
    axes.spines[["top", "right"]].set_visible(False)

    figure.tight_layout()
    figure.savefig(chart_file, dpi=150)
    plt.close(figure)


def draw_ratio_chart(ratio_rows, model, chart_file):
    """Draw one bar for each way of measuring the Turkish / English ratio."""
    measures = [row["measure"] for row in ratio_rows]
    ratios = [row["turkish_divided_by_english"] for row in ratio_rows]

    figure, axes = plt.subplots(figsize=(6, 4.5))
    bars = axes.bar(measures, ratios, width=0.5, color="#257de0")
    axes.bar_label(bars, fmt="%.2f", padding=3)
    axes.axhline(1, color="#444444", linestyle="--", label="no difference")
    axes.set_title(f"Turkish compared with English, by way of measuring\n{model}")
    axes.set_xlabel("Way of measuring")
    axes.set_ylabel("Turkish tokens / English tokens (ratio, no unit)")
    # Leave room above the tallest bar for its number and the legend.
    axes.set_ylim(0, max(ratios + [1]) * 1.25)
    axes.legend(frameon=False)
    axes.spines[["top", "right"]].set_visible(False)

    figure.tight_layout()
    figure.savefig(chart_file, dpi=150)
    plt.close(figure)


def main():
    """Count all articles, then write the tables, the summary and the charts."""
    config = load_yaml(CONFIG_FILE)
    model = config["model"]
    articles = read_articles(REPO_ROOT / config["data_path"])

    rows = [measure_article(article, model) for article in articles]
    summary = summarise(rows)
    ratio_rows = make_ratio_rows(summary)

    print_summary(summary)
    print()
    print(f"New counting calls in this run: {llm.new_count_calls} of {2 * len(rows)}")

    RESULTS_DIR.mkdir(exist_ok=True)
    save_csv(rows, RESULTS_DIR / "tokens.csv")
    save_csv(ratio_rows, RESULTS_DIR / "ratio_by_measure.csv")
    draw_article_chart(rows, model, RESULTS_DIR / "tokens_by_article.png")
    draw_ratio_chart(ratio_rows, model, RESULTS_DIR / "ratio_by_measure.png")
    print(f"Saved the tables and charts in {RESULTS_DIR}")


if __name__ == "__main__":
    main()
