from instruments.guitar import STANDARD_TUNING
from theory.scales import SCALE_MODES, get_note_index


DIATONIC_MODES = ("Major", "Dorian", "Phrygian", "Lydian", "Mixolydian", "Natural Minor", "Locrian")
DIATONIC_NAMES = ("Ionian", "Dorian", "Phrygian", "Lydian", "Mixolydian", "Aeolian", "Locrian")
MINOR_MODE_NAMES = {
    "Harmonic Minor": (
        "Harmonic Minor", "Locrian ♮6", "Ionian ♯5", "Dorian ♯4",
        "Phrygian Dominant", "Lydian ♯2", "Ultralocrian",
    ),
    "Melodic Minor": (
        "Melodic Minor", "Dorian ♭2", "Lydian Augmented", "Lydian Dominant",
        "Mixolydian ♭6", "Locrian ♮2", "Altered",
    ),
}


def _modal_position(notes):
    # Play consecutive scale tones, beginning with the modal root on the low E string.
    pitches = [get_note_index(note) for note in notes]
    low_e = STANDARD_TUNING[-1][1]
    start = low_e + (pitches[0] - low_e) % 12
    ascending = sorted({start + (pitch - start) % 12 for pitch in pitches})
    tones = [pitch + 12 * octave for octave in range(3) for pitch in ascending]
    rows = [
        tuple(pitch - open_midi for pitch in tones[index * 3:index * 3 + 3])
        for index, (_, open_midi) in enumerate(reversed(STANDARD_TUNING))
    ]
    # Some open-string positions leave a note below the next open string.
    shift = 12 if min(min(row) for row in rows) < 0 else 0
    return tuple(tuple(fret + shift for fret in row) for row in reversed(rows))


def _pentatonic_positions(root, mode):
    root_index = get_note_index(root)
    minor_root = (root_index - 3) % 12 if mode == "Major Pentatonic" else root_index
    pitches = {(minor_root + semitones) % 12 for semitones, _, _ in SCALE_MODES["Minor Pentatonic"]}
    anchor = (minor_root - STANDARD_TUNING[-1][1]) % 12
    string_frets = [
        [fret for fret in range(anchor, anchor + 13) if (open_midi + fret) % 12 in pitches]
        for _, open_midi in STANDARD_TUNING
    ]
    # Number the boxes from the one whose first low E note is the selected scale root.
    first_box = 1 if mode == "Major Pentatonic" else 0
    for index in range(5):
        box = (first_box + index) % 5
        rows = [frets[box:box + 2] for frets in string_frets]
        shift = 12 if min(row[0] for row in rows) >= 12 else 0
        position = tuple((first - shift, last - shift) for first, last in rows)
        first = min(row[0] for row in position)
        last = max(row[-1] for row in position)
        yield f"Shape {index + 1} · frets {first}–{last}", position


def build_fretboard_positions(mode, scale):
    """Return dropdown labels, roots, scale labels, and string-by-string fret positions."""
    notes = scale["notes"]
    if mode in ("Major Pentatonic", "Minor Pentatonic", "Blues"):
        return {
            label: (notes[0], scale, position)
            for label, position in _pentatonic_positions(notes[0], mode)
        }

    if mode in DIATONIC_MODES:
        start = DIATONIC_MODES.index(mode)
        names = DIATONIC_NAMES[start:] + DIATONIC_NAMES[:start]
    else:
        names = MINOR_MODE_NAMES[mode]

    positions = {}
    for index, (root, name) in enumerate(zip(notes, names)):
        rotated_notes = notes[index:] + notes[:index]
        degrees = []
        for degree, note in enumerate(rotated_notes):
            semitones = (get_note_index(note) - get_note_index(root)) % 12
            alteration = semitones - SCALE_MODES["Major"][degree][0]
            prefix = "#" * alteration if alteration > 0 else "b" * -alteration
            degrees.append(f"{prefix}{degree + 1}" if degree else "R")
        mode_scale = {"notes": rotated_notes, "degrees": degrees}
        positions[f"{root} {name}"] = (root, mode_scale, _modal_position(rotated_notes))
    return positions
