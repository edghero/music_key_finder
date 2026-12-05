from theory.chords import build_chord_finder_result
from theory.scales import get_note_index

NOTE_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")

IDENTIFIABLE_EXTENSIONS = {
    "Major": (
        "Triad", "6th", "add9", "add11", "Major 7th", "9th", "11th", "13th",
    ),
    "Minor": (
        "Triad", "6th", "add9", "add11", "7th", "Major 7th", "9th", "11th", "13th",
    ),
    "Dominant": ("Triad", "9th", "11th", "13th", "b9", "#9", "#11", "b13"),
    "Diminished": ("Triad", "7th"),
    "Augmented": ("Triad", "7th", "Major 7th"),
    "Sus2": ("Triad",),
    "Sus4": ("Triad",),
}

# Common spellings for chords that don't have their own option in the builder.
ADDITIONAL_PATTERNS = {
    "m7b5": (0, 3, 6, 10),
    "7sus2": (0, 2, 7, 10),
    "7sus4": (0, 5, 7, 10),
}


def build_chord_identification_index():
    """Group chord symbols by their exact set of pitch classes."""
    matches = {}
    for root_index, root in enumerate(NOTE_NAMES):
        for quality, extensions in IDENTIFIABLE_EXTENSIONS.items():
            for extension in extensions:
                chord = build_chord_finder_result(root, quality, extension)
                pitches = tuple(sorted(get_note_index(note) for note in chord["tones"]))
                matches.setdefault(pitches, []).append(chord["symbol"])

        for suffix, intervals in ADDITIONAL_PATTERNS.items():
            pitches = tuple(sorted((root_index + interval) % 12 for interval in intervals))
            matches.setdefault(pitches, []).append(root + suffix)

    return {",".join(map(str, pitches)): sorted(set(symbols)) for pitches, symbols in matches.items()}
