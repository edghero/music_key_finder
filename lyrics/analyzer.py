"""Core bilingual lyric syllable and prosody analyzer."""

from __future__ import annotations

import re
from statistics import mean
from typing import Any

from lyrics.english import analyze_english_word
from lyrics.spanish import find_sinalefa_candidates, stress_index_spanish, syllabify_spanish

WORD_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:['’][A-Za-z]+)?")
SPANISH_MARKERS = set("áéíóúüñÁÉÍÓÚÜÑ¿¡")
COMMON_SPANISH = {
    "el", "la", "los", "las", "de", "del", "que", "y", "en", "un", "una", "con", "mi", "tu",
    "amor", "cama", "dando", "vueltas", "estoy", "esperar", "ayer", "piel", "sábanas",
}
COMMON_ENGLISH = {
    "the", "and", "you", "i", "me", "my", "love", "heart", "don't", "cant", "can't", "music",
    "beautiful", "something", "tonight", "baby", "oh",
}


def normalize_language(language: str | None) -> str | None:
    if language is None or language == "auto":
        return None
    normalized = language.lower().strip()
    if normalized in {"es", "spanish", "español"}:
        return "es"
    if normalized in {"en", "english", "inglés"}:
        return "en"
    raise ValueError("language must be 'en', 'es', or None")


def detect_language(text: str) -> str:
    tokens = [token.lower() for token in WORD_RE.findall(text)]
    if any(char in SPANISH_MARKERS for char in text):
        return "es"
    spanish_hits = sum(token in COMMON_SPANISH for token in tokens)
    english_hits = sum(token in COMMON_ENGLISH for token in tokens)
    return "es" if spanish_hits > english_hits else "en"


def split_words(line: str) -> list[str]:
    return WORD_RE.findall(line)


def analyze_word(word: str, language: str | None = None) -> dict[str, Any]:
    lang = normalize_language(language) or detect_language(word)
    if lang == "es":
        syllables = syllabify_spanish(word)
        stress_index = stress_index_spanish(word, syllables)
        return {
            "word": word,
            "language": "es",
            "syllables": syllables,
            "syllable_count": len(syllables),
            "stress_index": stress_index,
            "stress_pattern": "".join("1" if idx == stress_index else "0" for idx in range(len(syllables))),
            "pronunciation": None,
            "method": "spanish_rules",
            "confidence": "medium",
            "unresolved": False,
            "musical": {"note_start": None, "note_end": None, "beat_position": None, "duration": None},
        }

    english = analyze_english_word(word)
    return {
        "word": word,
        "language": "en",
        "syllables": english["syllables"],
        "syllable_count": len(english["syllables"]),
        "stress_index": english["stress_index"],
        "stress_pattern": english["stress_pattern"],
        "pronunciation": english["pronunciation"],
        "method": english["method"],
        "confidence": english["confidence"],
        "unresolved": english["unresolved"],
        "musical": {"note_start": None, "note_end": None, "beat_position": None, "duration": None},
    }


def _line_stress_pattern(words: list[dict[str, Any]]) -> str:
    pattern: list[str] = []
    for word in words:
        stress_index = word.get("stress_index")
        for index in range(word["syllable_count"]):
            pattern.append("/" if stress_index == index else "-")
    return " ".join(pattern)


def analyze_line(line: str, language: str | None = None, line_number: int = 1, section: str | None = None) -> dict[str, Any]:
    lang = normalize_language(language) or detect_language(line)
    words = split_words(line)
    analyzed_words = [analyze_word(word, lang) for word in words]
    linguistic_count = sum(word["syllable_count"] for word in analyzed_words)

    sinalefa_candidates = find_sinalefa_candidates(words) if lang == "es" else []
    estimated_poetic = linguistic_count - len(sinalefa_candidates) if lang == "es" else None

    return {
        "line_number": line_number,
        "section": section,
        "text": line,
        "language": lang,
        "word_count": len(words),
        "linguistic_syllable_count": linguistic_count,
        "estimated_poetic_syllable_count": estimated_poetic,
        "sinalefa_candidates": sinalefa_candidates,
        "average_syllables_per_word": linguistic_count / len(words) if words else 0,
        "stress_pattern": _line_stress_pattern(analyzed_words),
        "words": analyzed_words,
    }


def _iter_lyric_lines(lyrics: str | list[str] | dict[str, list[str]]) -> list[tuple[str | None, int, str]]:
    rows: list[tuple[str | None, int, str]] = []
    if isinstance(lyrics, dict):
        for section, lines in lyrics.items():
            for index, line in enumerate(lines, start=1):
                if line.strip():
                    rows.append((section, index, line.strip()))
        return rows
    if isinstance(lyrics, str):
        lines = [line.strip() for line in lyrics.splitlines() if line.strip()]
    else:
        lines = [line.strip() for line in lyrics if line.strip()]
    return [(None, index, line) for index, line in enumerate(lines, start=1)]


def add_density_diagnostics(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_section: dict[str, list[dict[str, Any]]] = {}
    for line in results:
        by_section.setdefault(line.get("section") or "Lyrics", []).append(line)

    for lines in by_section.values():
        counts = [line["linguistic_syllable_count"] for line in lines]
        section_mean = mean(counts) if counts else 0
        for line in lines:
            diff = line["linguistic_syllable_count"] - section_mean
            if diff >= 3:
                flag = "higher syllabic density"
            elif diff <= -3:
                flag = "lower syllabic density"
            else:
                flag = "similar density"
            line["density"] = {
                "density_flag": flag,
                "section_mean": round(section_mean, 2),
                "difference_from_section_mean": round(diff, 2),
            }
    return results


def analyze_lyrics(lyrics: str | list[str] | dict[str, list[str]], language: str | None = None) -> list[dict[str, Any]]:
    normalized_language = normalize_language(language)
    results = [
        analyze_line(line, normalized_language, line_number=line_number, section=section)
        for section, line_number, line in _iter_lyric_lines(lyrics)
    ]
    return add_density_diagnostics(results)
