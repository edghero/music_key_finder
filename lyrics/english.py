"""English syllable and stress helpers with optional CMUdict support."""

from __future__ import annotations

import re

try:  # Optional dependency: improves English stress and syllable counts.
    import pronouncing  # type: ignore
except ImportError:  # pragma: no cover - depends on local environment
    pronouncing = None

VOWEL_RE = re.compile(r"[aeiouy]+", re.IGNORECASE)


def _simple_syllable_chunks(word: str, target_count: int | None = None) -> list[str]:
    clean = re.sub(r"[^A-Za-z']", "", word).lower()
    if not clean:
        return []
    groups = list(VOWEL_RE.finditer(clean))
    if not groups:
        return [clean]

    chunks: list[str] = []
    start = 0
    for group in groups[:-1]:
        split_at = min(group.end() + 1, len(clean))
        chunks.append(clean[start:split_at])
        start = split_at
    chunks.append(clean[start:])

    chunks = [chunk for chunk in chunks if chunk]
    if clean.endswith("e") and len(chunks) > 1 and chunks[-1] == "e":
        last = chunks.pop()
        chunks[-1] += last

    if target_count and target_count > 0:
        while len(chunks) > target_count:
            chunks[-2] += chunks.pop()
        while len(chunks) < target_count and any(len(chunk) > 2 for chunk in chunks):
            index = max(range(len(chunks)), key=lambda i: len(chunks[i]))
            chunk = chunks.pop(index)
            midpoint = max(1, len(chunk) // 2)
            chunks[index:index] = [chunk[:midpoint], chunk[midpoint:]]
    return chunks or [clean]


def heuristic_syllable_count(word: str) -> int:
    chunks = _simple_syllable_chunks(word)
    count = len(chunks)
    clean = re.sub(r"[^A-Za-z]", "", word).lower()
    if clean.endswith("e") and not clean.endswith(("le", "ue")) and count > 1:
        count -= 1
    return max(count, 1)


def analyze_english_word(word: str) -> dict:
    clean = re.sub(r"[^A-Za-z']", "", word).lower()
    if not clean:
        return {
            "syllables": [],
            "stress_index": None,
            "stress_pattern": "",
            "pronunciation": None,
            "method": "unknown",
            "confidence": "low",
            "unresolved": True,
        }

    if pronouncing is not None:
        phones = pronouncing.phones_for_word(clean)
        if phones:
            pronunciation = phones[0]
            stresses = pronouncing.stresses(pronunciation)
            syllable_count = max(len(stresses), 1)
            stress_index = None
            for marker in ("1", "2"):
                if marker in stresses:
                    stress_index = stresses.index(marker)
                    break
            return {
                "syllables": _simple_syllable_chunks(clean, syllable_count),
                "stress_index": stress_index,
                "stress_pattern": stresses,
                "pronunciation": pronunciation,
                "method": "cmudict",
                "confidence": "high",
                "unresolved": False,
            }

    count = heuristic_syllable_count(clean)
    syllables = _simple_syllable_chunks(clean, count)
    stress_index = 0 if syllables else None
    return {
        "syllables": syllables,
        "stress_index": stress_index,
        "stress_pattern": "?" * len(syllables),
        "pronunciation": None,
        "method": "heuristic",
        "confidence": "low",
        "unresolved": False,
    }
