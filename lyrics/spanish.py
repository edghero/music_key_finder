"""Spanish syllabification and stress helpers for lyric analysis."""

from __future__ import annotations

import re
import unicodedata

VOWELS = set("aeiouáéíóúüAEIOUÁÉÍÓÚÜ")
STRONG_VOWELS = set("aáeéoóAÁEÉOÓ")
WEAK_VOWELS = set("iíuúüIÍUÚÜ")
ACCENTED_VOWELS = set("áéíóúÁÉÍÓÚ")
DIGRAPHS = ("ch", "ll", "rr")
VALID_ONSETS = {
    "bl", "br", "cl", "cr", "dr", "fl", "fr", "gl", "gr", "pl", "pr", "tr", "tl",
    "ch", "ll", "rr",
}


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text)
    return "".join(char for char in normalized if unicodedata.category(char) != "Mn")


def is_vowel(char: str) -> bool:
    return char in VOWELS


def normalize_word(word: str) -> str:
    return word.strip().lower()


def _vowel_groups(word: str) -> list[tuple[int, int]]:
    groups: list[tuple[int, int]] = []
    index = 0
    while index < len(word):
        if not is_vowel(word[index]):
            index += 1
            continue
        start = index
        index += 1
        while index < len(word) and is_vowel(word[index]) and not _is_hiatus(word[index - 1], word[index]):
            index += 1
        groups.append((start, index))
    return groups


def _is_hiatus(left: str, right: str) -> bool:
    if left in ACCENTED_VOWELS and strip_accents(left).lower() in {"i", "u"}:
        return True
    if right in ACCENTED_VOWELS and strip_accents(right).lower() in {"i", "u"}:
        return True
    return left in STRONG_VOWELS and right in STRONG_VOWELS


def _split_consonants_between(left_vowel_end: int, right_vowel_start: int, word: str) -> int:
    cluster = word[left_vowel_end:right_vowel_start]
    if not cluster:
        return left_vowel_end
    if len(cluster) == 1:
        return left_vowel_end
    if len(cluster) == 2:
        return right_vowel_start - 2 if cluster in DIGRAPHS else right_vowel_start - 1
    onset_two = cluster[-2:]
    if onset_two in VALID_ONSETS:
        return right_vowel_start - 2
    return right_vowel_start - 1


def syllabify_spanish(word: str) -> list[str]:
    clean = normalize_word(word)
    if not clean:
        return []
    groups = _vowel_groups(clean)
    if not groups:
        return [clean]
    if len(groups) == 1:
        return [clean]

    breaks: list[int] = []
    for current, nxt in zip(groups, groups[1:]):
        breaks.append(_split_consonants_between(current[1], nxt[0], clean))

    syllables: list[str] = []
    start = 0
    for brk in breaks:
        syllables.append(clean[start:brk])
        start = brk
    syllables.append(clean[start:])
    return [syllable for syllable in syllables if syllable]


def stress_index_spanish(word: str, syllables: list[str]) -> int | None:
    if not syllables:
        return None
    for index, syllable in enumerate(syllables):
        if any(char in ACCENTED_VOWELS for char in syllable):
            return index

    plain = strip_accents(normalize_word(word))
    if plain.endswith(("n", "s", "a", "e", "i", "o", "u")):
        return max(len(syllables) - 2, 0)
    return len(syllables) - 1


def starts_with_vowel_sound(word: str) -> bool:
    clean = normalize_word(word).lstrip("h")
    return bool(clean) and is_vowel(clean[0])


def ends_with_vowel_sound(word: str) -> bool:
    clean = normalize_word(word)
    return bool(clean) and is_vowel(clean[-1])


def find_sinalefa_candidates(words: list[str]) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    for left, right in zip(words, words[1:]):
        if ends_with_vowel_sound(left) and starts_with_vowel_sound(right):
            candidates.append({"left_word": left, "right_word": right})
    return candidates
