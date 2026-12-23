from theory.borrowed_chords import MODAL_INTERCHANGE_MODES
from theory.chords import MAJOR_CHORDS, MAJOR_ROMAN, MINOR_CHORDS, MINOR_ROMAN, build_chords, build_triad_tones
from theory.progression_analysis import parse_progression
from theory.scales import MAJOR_PATTERN, MINOR_PATTERN, build_spelled_scale, get_note_index, spell_interval


PARALLEL_MODES = {
    **MODAL_INTERCHANGE_MODES,
    "Ionian": {"pattern": MAJOR_PATTERN, "chords": MAJOR_CHORDS, "romans": MAJOR_ROMAN},
    "Locrian": {
        "pattern": [1, 2, 2, 1, 2, 2, 2],
        "chords": ["°", "", "m", "m", "", "", "m"],
        "romans": ["i°", "bII", "biii", "iv", "bV", "bVI", "bvii"],
    },
}
TRIAD_SUFFIX = {"Major": "", "Minor": "m", "Diminished": "°", "Augmented": "+"}


def _numeral(roman):
    if roman.startswith("b"):
        return "♭" + roman[1:]
    if roman.startswith("#"):
        return "♯" + roman[1:]
    return roman


def build_borrowing_catalog(root, home_mode):
    pattern, qualities = (MAJOR_PATTERN, MAJOR_CHORDS) if home_mode == "major" else (MINOR_PATTERN, MINOR_CHORDS)
    home_scale = build_spelled_scale(root, pattern)
    home = {(get_note_index(note), quality) for note, quality in zip(home_scale, qualities)}
    chords = {}
    reference = []
    for mode, data in PARALLEL_MODES.items():
        scale = build_spelled_scale(root, data["pattern"])
        symbols = build_chords(scale, data["chords"])
        scale_pitches = {get_note_index(note) for note in scale}
        reference.append({"Mode": mode, "Notes": " – ".join(scale), "Chords": " – ".join(symbols)})
        for index, (note, quality, roman, symbol) in enumerate(zip(scale, data["chords"], data["romans"], symbols)):
            identity = (get_note_index(note), quality)
            if identity in home:
                continue
            sources = chords.setdefault(identity, {})
            sources[mode] = {
                "symbol": symbol,
                "numeral": _numeral(roman),
                "tones": build_triad_tones(scale, index),
                "scale_pitches": scale_pitches,
                "spellings": {get_note_index(note): note for note in scale},
            }
    return chords, reference


def matching_borrowed_sources(chord, catalog):
    suffix = TRIAD_SUFFIX.get(chord.triad_quality)
    sources = catalog.get((chord.pitch, suffix), {})
    return {mode: variant for mode, variant in sources.items() if chord.tones <= variant["scale_pitches"]}


def build_borrowed_example(key, borrowed, melody_note=None):
    tonic = key.root + ("m" if key.mode == "minor" else "")
    tonic_numeral = "i" if key.mode == "minor" else "I"
    symbol, roman = borrowed["symbol"], borrowed["numeral"]
    symbols = [tonic, symbol, tonic]
    numerals = [tonic_numeral, roman, tonic_numeral]
    color_index = 1
    if roman == "iv" and key.mode == "major":
        fourth = spell_interval(key.root, 5, 3)
        symbols.insert(1, fourth)
        numerals.insert(1, "IV")
        color_index = 2
        natural_six = spell_interval(key.root, 9, 5)
        lowered_six = spell_interval(key.root, 8, 5)
        fifth = spell_interval(key.root, 7, 4)
        cue = f"Listen for {natural_six} → {lowered_six} → {fifth} as the major IV turns minor and returns home."
    elif roman == "♭VII" and key.mode == "major":
        fourth = spell_interval(key.root, 5, 3)
        symbols.insert(2, fourth)
        numerals.insert(2, "IV")
        cue = "Listen to the lowered seventh degree before IV brings the phrase back toward the tonic."
    elif roman == "II" and key.mode == "major":
        raised_fourth = spell_interval(key.root, 6, 3)
        cue = f"Listen for {raised_fourth}, the raised fourth in the borrowed chord."
    else:
        cue = f"Hear how {symbol} changes the color before the phrase returns to {tonic}."

    chords = parse_progression(" ".join(symbols))
    voicings = [list(chord.voicing) for chord in chords]
    if roman == "iv" and key.mode == "major":
        lowered_pitch = get_note_index(lowered_six)
        middle = next(note for note in voicings[color_index][1:] if note % 12 == lowered_pitch)
        for notes, target in ((voicings[1], middle + 1), (voicings[-1], middle - 1)):
            notes[1:] = sorted(target if note % 12 == target % 12 else note for note in notes[1:])
    if melody_note:
        root = chords[color_index].pitch
        melody = 72 + root + (get_note_index(melody_note) - root) % 12
        voicings[color_index] = sorted(set([*voicings[color_index], melody]))
    return {
        "key": key.name,
        "chords": symbols,
        "numerals": numerals,
        "voicings": voicings,
        "description": cue,
        "play_label": "Play in context",
    }
