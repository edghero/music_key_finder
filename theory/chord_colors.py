from theory.chords import build_chord_finder_result
from theory.scales import get_note_index, spell_interval


TRIAD_QUALITIES = {"": "Major", "m": "Minor", "°": "Diminished"}
COLOR_CHOICES = {
    "Major": (
        ("Triad", "", "Listen to the plain major triad as a starting point."),
        ("add9", "add9", "The added ninth leaves the triad intact and gives the top of the chord more space."),
        ("Major 7th", "maj7", "The major seventh adds tension a half step below the root."),
        ("6th", "(add6)", "The sixth adds warmth without the half-step pull of a major seventh."),
    ),
    "Minor": (
        ("Triad", "", "Listen to the plain minor triad as a starting point."),
        ("7th", "7", "The minor seventh gives the chord a softer edge."),
        ("add9", "add9", "The ninth sits a half step below the minor third by pitch class."),
        ("9th", "9", "The seventh and ninth add color while the minor third keeps the chord grounded."),
    ),
    "Diminished": (
        ("Triad", "°", "The tritone gives the triad a strong sense of tension."),
        ("Half-diminished 7th", "ø7", "The minor seventh softens the diminished triad and works well before a dominant."),
        ("7th", "°7", "The diminished seventh stacks another minor third and intensifies the pull toward the next chord."),
    ),
    "Dominant": (
        ("Triad", "7", "The third and seventh pull toward the tonic."),
        ("9th", "9", "The natural ninth adds color while the dominant still points to the tonic."),
        ("b9", "7♭9", ""),
        ("#11", "7♯11", ""),
    ),
}


def chord_color_choices(romans, scale, chord_pattern):
    choices = {
        f"{roman} · {note}{quality}": index
        for index, (roman, note, quality) in enumerate(zip(romans, scale, chord_pattern))
    }
    choices[f"V7 · {scale[4]}7"] = None
    return choices


def _build_chord(root, quality, extension="Triad"):
    if extension == "Half-diminished 7th":
        result = build_chord_finder_result(root, quality, "Triad")
        result["tones"].append(spell_interval(root, 10, 6))
        result["degrees"].append("b7")
        result["symbol"] = f"{root}m7b5"
        return result
    return build_chord_finder_result(root, quality, extension)


def _voicing(chord):
    root = get_note_index(chord["tones"][0])
    notes = [48 + root]
    for note, degree in zip(chord["tones"], chord["degrees"]):
        interval = (get_note_index(note) - root) % 12
        if degree.lstrip("#b") in ("9", "11", "13"):
            interval += 12
        notes.append(60 + root + interval)
    return sorted(notes)


def build_chord_colors(romans, scale, chord_pattern, degree):
    dominant = degree is None
    index = 4 if dominant else degree
    root = scale[index]
    quality = "Dominant" if dominant else TRIAD_QUALITIES[chord_pattern[index]]
    roman = "V" if dominant else romans[index].rstrip("°")
    base = _build_chord(root, quality)
    base_pitches = {get_note_index(note) for note in base["tones"]}
    key_pitches = {get_note_index(note) for note in scale}
    colors = []
    for extension, suffix, cue in COLOR_CHOICES[quality]:
        chord = _build_chord(root, quality, extension)
        added = [note for note in chord["tones"] if get_note_index(note) not in base_pitches]
        resolution = None
        if extension in ("b9", "#11"):
            target = scale[4] if extension == "b9" else scale[0]
            cue = f"Listen for {added[-1]} dropping a half step to {target} as the chord resolves."
            resolution = _voicing(chord)[-1] - 1
        colors.append({
            **chord,
            "numeral": roman + suffix,
            "added": added,
            "outside_key": [note for note in chord["tones"] if get_note_index(note) not in key_pitches],
            "cue": cue,
            "resolution": resolution,
        })
    return colors


def describe_melody_note(note, chord):
    pitch = get_note_index(note)
    by_pitch = {get_note_index(tone): tone for tone in chord["tones"]}
    if pitch in by_pitch:
        return f"Chord tone ({by_pitch[pitch]})"
    neighbors = [by_pitch[neighbor] for neighbor in ((pitch - 1) % 12, (pitch + 1) % 12) if neighbor in by_pitch]
    if neighbors:
        return f"Half-step tension with {' and '.join(neighbors)}"
    return "Outside the chord"


def build_color_example(scale, romans, chord_pattern, degree, color, key, melody_note=None):
    tonic = _build_chord(scale[0], TRIAD_QUALITIES[chord_pattern[0]])
    dominant = _build_chord(scale[4], "Dominant")
    if degree in (None, 0, 4, 6):
        approach_quality = TRIAD_QUALITIES[chord_pattern[1]]
        approach_extension = "Half-diminished 7th" if approach_quality == "Diminished" else "7th"
        approach = _build_chord(scale[1], approach_quality, approach_extension)
        approach_roman = "iiø7" if approach_quality == "Diminished" else "ii7"
        if degree == 0:
            sequence = [approach, dominant, color]
            numerals = [approach_roman, "V7", color["numeral"]]
            color_index = 2
        else:
            sequence = [approach, color, tonic]
            numerals = [approach_roman, color["numeral"], romans[0]]
            color_index = 1
    else:
        sequence = [tonic, color, dominant, tonic]
        numerals = [romans[0], color["numeral"], "V7", romans[0]]
        color_index = 1

    voicings = [_voicing(chord) for chord in sequence]
    if color["resolution"] is not None:
        voicings[-1] = sorted(set([*voicings[-1], color["resolution"]]))
    if melody_note:
        root = get_note_index(color["tones"][0])
        melody = 72 + root + (get_note_index(melody_note) - root) % 12
        notes = voicings[color_index]
        voicings[color_index] = sorted(set([*notes, melody]))
    return {
        "key": key,
        "chords": [chord["symbol"] for chord in sequence],
        "numerals": numerals,
        "voicings": voicings,
        "description": color["cue"],
        "play_label": "Play in context",
    }
