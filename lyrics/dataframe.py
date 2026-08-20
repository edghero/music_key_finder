"""DataFrame helpers for lyric analysis results."""

from __future__ import annotations

from typing import Any

import pandas as pd


def lyrics_to_dataframe(results: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for line in results:
        density = line.get("density", {})
        rows.append(
            {
                "section": line.get("section"),
                "line_number": line["line_number"],
                "text": line["text"],
                "language": line["language"],
                "word_count": line["word_count"],
                "syllable_count": line["linguistic_syllable_count"],
                "estimated_poetic_syllable_count": line.get("estimated_poetic_syllable_count"),
                "average_syllables_per_word": round(line["average_syllables_per_word"], 2),
                "stress_pattern": line["stress_pattern"],
                "sinalefa_candidates": len(line.get("sinalefa_candidates", [])),
                "density_flag": density.get("density_flag"),
                "section_mean": density.get("section_mean"),
                "difference_from_section_mean": density.get("difference_from_section_mean"),
            }
        )
    return pd.DataFrame(rows)
