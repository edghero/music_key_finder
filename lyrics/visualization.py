"""Optional matplotlib visualizations for lyric analysis."""

from __future__ import annotations

from typing import Any


def plot_syllable_counts(results: list[dict[str, Any]], section: str | None = None):
    import matplotlib.pyplot as plt

    lines = [line for line in results if section is None or line.get("section") == section]
    labels = [f"{line['line_number']}. {line['text']}" for line in lines]
    counts = [line["linguistic_syllable_count"] for line in lines]

    fig, ax = plt.subplots(figsize=(10, max(3, len(lines) * 0.45)))
    ax.barh(labels, counts)
    ax.invert_yaxis()
    ax.set_xlabel("Linguistic syllables")
    ax.set_ylabel("Lyric line")
    ax.set_title("Lyric syllable density")
    for index, count in enumerate(counts):
        ax.text(count + 0.1, index, str(count), va="center")
    fig.tight_layout()
    return fig
