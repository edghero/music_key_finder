from __future__ import annotations

import re
from dataclasses import dataclass

from theory.chords import build_chord_finder_result
from theory.scales import SCALE_MODES, get_note_index, spell_interval


KEY_ROOTS = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
ROMAN_BY_INTERVAL = ("I", "♭II", "II", "♭III", "III", "IV", "♯IV", "V", "♭VI", "VI", "♭VII", "VII")
MAJOR_TRIADS = ("Major", "Minor", "Minor", "Major", "Major", "Minor", "Diminished")
MINOR_TRIADS = ("Minor", "Diminished", "Major", "Minor", "Minor", "Major", "Major")
CHORD_TOKEN = re.compile(r"([A-Ga-g][#b]{0,2})([^/]*)(?:/([A-Ga-g][#b]{0,2}))?")
SEPARATORS = re.compile(r"[\s,;|\-–—→]+")
CHORD_TYPES = {
    "": ("Major", "Triad", ""),
    "maj": ("Major", "Triad", ""),
    "M": ("Major", "Triad", ""),
    "m": ("Minor", "Triad", ""),
    "min": ("Minor", "Triad", ""),
    "dim": ("Diminished", "Triad", "°"),
    "°": ("Diminished", "Triad", "°"),
    "aug": ("Augmented", "Triad", "+"),
    "+": ("Augmented", "Triad", "+"),
    "sus2": ("Sus2", "Triad", "sus2"),
    "sus4": ("Sus4", "Triad", "sus4"),
    "sus": ("Sus4", "Triad", "sus4"),
    "7": ("Dominant", "Triad", "7"),
    "maj7": ("Major", "Major 7th", "maj7"),
    "M7": ("Major", "Major 7th", "maj7"),
    "Δ7": ("Major", "Major 7th", "maj7"),
    "m7": ("Minor", "7th", "7"),
    "min7": ("Minor", "7th", "7"),
    "m(maj7)": ("Minor", "Major 7th", "(maj7)"),
    "mmaj7": ("Minor", "Major 7th", "(maj7)"),
    "dim7": ("Diminished", "7th", "°7"),
    "°7": ("Diminished", "7th", "°7"),
    "m7b5": ("Diminished", "Triad", "ø7"),
    "ø": ("Diminished", "Triad", "ø7"),
    "ø7": ("Diminished", "Triad", "ø7"),
    "6": ("Major", "6th", "(add6)"),
    "m6": ("Minor", "6th", "(add6)"),
    "add9": ("Major", "add9", "add9"),
    "madd9": ("Minor", "add9", "add9"),
    "9": ("Dominant", "9th", "9"),
    "maj9": ("Major", "9th", "maj9"),
    "m9": ("Minor", "9th", "9"),
}


@dataclass(frozen=True)
class Chord:
    symbol: str
    root: str
    pitch: int
    quality: str
    suffix: str
    tones: frozenset[int]
    voicing: tuple[int, ...]
    bass: str | None

    @property
    def triad_quality(self):
        return "Major" if self.quality == "Dominant" else self.quality


@dataclass(frozen=True)
class Key:
    root: str
    mode: str

    @property
    def name(self):
        return f"{self.root} {self.mode}"


def parse_progression(text):
    tokens = SEPARATORS.split(text.strip())
    tokens = [token for token in tokens if token]
    if not 2 <= len(tokens) <= 32:
        raise ValueError("Enter between 2 and 32 chords.")

    chords = []
    for token in tokens:
        normalized = token.replace("♯", "#").replace("♭", "b")
        parsed = CHORD_TOKEN.fullmatch(normalized)
        if not parsed or parsed[2] not in CHORD_TYPES:
            raise ValueError(f"Unsupported chord symbol {token!r}. Try symbols such as Am, D7, Fmaj7, or C/E.")
        root, suffix, bass = parsed.groups()
        root = root[0].upper() + root[1:]
        if bass:
            bass = bass[0].upper() + bass[1:]
        quality, extension, roman_suffix = CHORD_TYPES[suffix]
        result = build_chord_finder_result(root, quality, extension)
        pitch = get_note_index(root)
        intervals = [(get_note_index(tone) - pitch) % 12 for tone in result["tones"]]
        if roman_suffix == "ø7":
            intervals.append(10)
        if extension in ("add9", "9th"):
            intervals[-1] += 12
        symbol = root + suffix + (f"/{bass}" if bass else "")
        bass_pitch = get_note_index(bass) if bass else pitch
        chords.append(Chord(
            symbol=symbol,
            root=root,
            pitch=pitch,
            quality=quality,
            suffix=roman_suffix,
            tones=frozenset((pitch + interval) % 12 for interval in intervals),
            voicing=(48 + bass_pitch, *(60 + pitch + interval for interval in sorted(intervals))),
            bass=bass,
        ))
    return chords


def _scale_intervals(mode):
    return tuple(semitones for semitones, _, _ in SCALE_MODES[mode])


def _fits_scale(chord, tonic, mode, qualities):
    intervals = _scale_intervals(mode)
    degree = (chord.pitch - tonic) % 12
    if degree not in intervals:
        return False
    quality = qualities[intervals.index(degree)]
    return (
        chord.triad_quality in (quality, "Sus2", "Sus4")
        and all((tone - tonic) % 12 in intervals for tone in chord.tones)
    )


def _roman(chord, tonic):
    base = ROMAN_BY_INTERVAL[(chord.pitch - tonic) % 12]
    if chord.triad_quality in ("Minor", "Diminished"):
        base = base.lower()
    return base + chord.suffix


def _read_chord(chord, following, key):
    tonic = get_note_index(key.root)
    degree = (chord.pitch - tonic) % 12
    roman = _roman(chord, tonic)
    major = key.mode == "major"
    scale, qualities = ("Major", MAJOR_TRIADS) if major else ("Natural Minor", MINOR_TRIADS)
    diatonic = _fits_scale(chord, tonic, scale, qualities)
    resolves_by_fifth = following is not None and (chord.pitch - following.pitch) % 12 == 7

    if not major and (
        (degree == 7 and chord.triad_quality == "Major")
        or (degree == 11 and chord.triad_quality == "Diminished")
    ) and all((tone - tonic) % 12 in _scale_intervals("Harmonic Minor") for tone in chord.tones):
        return roman, "Harmonic minor", "The raised seventh adds a pull toward the minor tonic.", 3

    if (
        not diatonic and resolves_by_fifth and chord.triad_quality == "Major"
        and chord.suffix in ("", "7", "9") and following.pitch != tonic
        and following.triad_quality in ("Major", "Minor")
        and _fits_scale(following, tonic, scale, qualities)
    ):
        target = _roman(following, tonic)
        if following.suffix:
            target = target.removesuffix(following.suffix)
        prefix = "V" + chord.suffix
        return f"{prefix}/{target}", "Secondary dominant", f"Acts as a temporary dominant for {following.symbol}.", 2

    if diatonic:
        if degree == 0:
            return roman, "Tonic", "The home chord in this key.", 3
        if degree == 7 and chord.triad_quality == "Major":
            note = "Resolves to the tonic." if resolves_by_fifth else "Creates a pull toward the tonic."
            return roman, "Dominant", note, 3
        if degree in (2, 5):
            return roman, "Predominant", "Can prepare a move toward the dominant.", 3
        return roman, "Diatonic", "Fits the notes of the key.", 3

    other_scale, other_qualities = ("Natural Minor", MINOR_TRIADS) if major else ("Major", MAJOR_TRIADS)
    if _fits_scale(chord, tonic, other_scale, other_qualities):
        parallel = f"{key.root} {'minor' if major else 'major'}"
        note = f"Borrowed from {parallel}."
        if degree == 5 and major and following and following.pitch == tonic and following.triad_quality == "Major":
            flat_six = spell_interval(key.root, 8, 5)
            fifth = spell_interval(key.root, 7, 4)
            note += f" Listen for {flat_six} falling a half step to {fifth}."
        return roman, "Borrowed chord", note, 1

    return roman, "Chromatic", "Contains notes outside the key.", -2


def analyze_progression(chords, key):
    rows = []
    fit = 0
    tonic = get_note_index(key.root)
    tonic_quality = "Major" if key.mode == "major" else "Minor"
    for index, chord in enumerate(chords):
        following = chords[index + 1] if index + 1 < len(chords) else None
        roman, role, detail, score = _read_chord(chord, following, key)
        fit += score
        if chord.pitch == tonic and chord.triad_quality == tonic_quality:
            fit += 1
            if index in (0, len(chords) - 1):
                fit += 1
        if (
            following and following.pitch == tonic and following.triad_quality == tonic_quality
            and role in ("Dominant", "Harmonic minor")
        ):
            fit += 3
        if chord.bass:
            detail += f" Bass note is {chord.bass}."
        rows.append({"Chord": chord.symbol, "Roman numeral": roman, "Role": role, "What to listen for": detail})
    return {"key": key.name, "rows": rows, "score": fit}


def suggest_progression_keys(chords):
    names = {get_note_index(root): root for root in KEY_ROOTS}
    for chord in reversed(chords):
        names[chord.pitch] = chord.root
    readings = [
        analyze_progression(chords, Key(root, mode))
        for root in names.values()
        for mode in ("major", "minor")
    ]
    readings.sort(key=lambda result: result["score"], reverse=True)
    cutoff = readings[0]["score"] - 1
    return [result for result in readings[:3] if result["score"] >= cutoff]
