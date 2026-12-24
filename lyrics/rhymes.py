from functools import lru_cache
import re

from lyrics.english import pronouncing
from lyrics.spanish import ACCENTED_VOWELS, STRONG_VOWELS, VOWELS, syllabify_spanish, stress_index_spanish


VOWEL_MARKS = str.maketrans("áéíóúü", "aeiouu")


def _english_key(phones):
    return tuple(re.sub(r"[012]", "", phone) for phone in pronouncing.rhyming_part(phones).split())


def _nucleus(syllable):
    vowels = [index for index, char in enumerate(syllable) if char in VOWELS]
    for vowel_set in (ACCENTED_VOWELS, STRONG_VOWELS):
        for index in vowels:
            if syllable[index] in vowel_set:
                return index
    return vowels[0] if vowels else None


def _spanish_rhyme(word, vowel_only):
    word = word.lower().replace("h", "")
    word = re.sub(r"(?<=[qg])u(?=[eiéí])", "", word)
    if word.endswith("y"):
        word = word[:-1] + "i"
    syllables = syllabify_spanish(word)
    index = stress_index_spanish(word, syllables)
    if index is None or _nucleus(syllables[index]) is None:
        return ()
    tail = syllables[index:]
    if vowel_only:
        return tuple(syllable[pos].translate(VOWEL_MARKS) for syllable in tail
                     if (pos := _nucleus(syllable)) is not None)
    return tuple(("".join(tail)[_nucleus(tail[0]):]).translate(VOWEL_MARKS))


def rhyme_rows(lines, spanish_style):
    groups = {}
    rows = []
    for line in lines:
        if not line["words"]:
            continue
        word = line["words"][-1]
        if line["language"] == "es":
            sound = _spanish_rhyme(word["word"], spanish_style == "Vowel rhyme")
        elif pronouncing and word["pronunciation"]:
            sound = _english_key(word["pronunciation"])
        else:
            sound = ()
        section = groups.setdefault(line["section"], {})
        rhyme = "—"
        if sound:
            index = section.setdefault((line["language"], sound), len(section))
            rhyme = chr(65 + index) if index < 26 else f"A{index - 25}"
        rows.append({"Section": line["section"], "Line": line["line_number"], "Ending": word["word"],
                     "Language": line["language"], "Rhyme": rhyme})
    return rows


def _one_phone_apart(left, right):
    if len(left) == len(right):
        return sum(a != b for a, b in zip(left, right)) == 1
    if len(left) < len(right):
        left, right = right, left
    return len(left) == len(right) + 1 and any(left[:i] + left[i + 1:] == right for i in range(len(left)))


@lru_cache(maxsize=32)
def english_rhyme_suggestions(word):
    if not pronouncing:
        return (), ()
    word = word.strip().lower().replace("’", "'")
    pronunciations = pronouncing.phones_for_word(word)
    if not pronunciations:
        return (), ()
    target = _english_key(pronunciations[0])
    perfect = set(pronouncing.rhymes(word))
    near = []
    if target:
        candidates = set(pronouncing.search(rf"{re.escape(target[0])}[12]"))
        for candidate in sorted(candidates - perfect - {word}, key=lambda item: (len(item), item)):
            if not candidate.isalpha():
                continue
            for phones in pronouncing.phones_for_word(candidate):
                ending = _english_key(phones)
                if ending and ending[0] == target[0] and _one_phone_apart(ending[1:], target[1:]):
                    near.append(candidate)
                    break
            if len(near) == 12:
                break
    return tuple(sorted(perfect, key=lambda item: (len(item), item))[:12]), tuple(near)
