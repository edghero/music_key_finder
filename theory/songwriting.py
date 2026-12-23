from dataclasses import replace

from theory.chords import build_chord_finder_result
from theory.progression_analysis import CHORD_TOKEN, CHORD_TYPES, parse_progression
from theory.scales import get_note_index, spell_interval


ENDING_GOALS = ("More resolved", "Leave it open", "Lead into the chorus")


def build_endings(chords, key, goal):
    minor = key.mode == "minor"
    root = key.root
    tonic = root + ("m" if minor else "")
    subdominant = spell_interval(root, 5, 3) + ("m" if minor else "")
    dominant = spell_interval(root, 7, 4)
    supertonic = spell_interval(root, 2, 1) + ("°" if minor else "m")

    if goal == "More resolved":
        endings = [
            ((dominant + "7", tonic), "The dominant seventh pulls firmly back to the tonic."),
            ((subdominant, tonic), "The move from the fourth degree to the tonic gives a gentler close."),
        ]
    elif goal == "Leave it open":
        endings = [
            ((subdominant, dominant), "Ending on the dominant leaves room for the next phrase to answer."),
            ((supertonic, dominant + "7"), "The predominant sets up the dominant seventh and leaves its tension in the air."),
        ]
    else:
        endings = [
            ((dominant + "7", tonic), f"The dominant seventh leads into {tonic}. The last chord previews the start of the chorus."),
            ((supertonic, dominant + "7", tonic), f"An extra chord builds toward {tonic}. The last chord previews the start of the chorus."),
        ]

    lead_in = chords[:max(1, len(chords) - 2)]
    suggestions = [(lead_in + parse_progression(" ".join(symbols)), cue) for symbols, cue in endings]
    original = [chord.voicing for chord in chords]
    return [
        (progression, cue) for progression, cue in suggestions
        if [chord.voicing for chord in progression] != original
    ]


def _chord_tone_names(chord):
    _, suffix, _ = CHORD_TOKEN.fullmatch(chord.symbol).groups()
    quality, extension, roman_suffix = CHORD_TYPES[suffix]
    notes = build_chord_finder_result(chord.root, quality, extension)["tones"]
    if roman_suffix == "ø7":
        notes.append(spell_interval(chord.root, 10, 6))
    return {get_note_index(note): note for note in notes}


def smooth_bass_line(chords):
    # Keep the first bass in place. Later choices can use nearby octaves.
    first = chords[0].voicing[0]
    paths = {first: (0, (first,))}
    for index, chord in enumerate(chords[1:], start=1):
        if chord.bass or index == len(chords) - 1:
            pitches = {chord.voicing[0] % 12}
        else:
            pitches = chord.tones
        next_paths = {}
        for bass in range(40, 60):
            if bass % 12 not in pitches:
                continue
            inversion_cost = 0 if chord.bass or bass % 12 == chord.pitch else 2
            next_paths[bass] = min(
                (cost + 3 * abs(bass - previous) + inversion_cost, (*path, bass))
                for previous, (cost, path) in paths.items()
            )
        paths = next_paths

    _, bass_line = min(paths.values())
    arranged = []
    bass_names = []
    for chord, bass in zip(chords, bass_line):
        pitch = bass % 12
        name = chord.bass or _chord_tone_names(chord)[pitch]
        symbol = chord.symbol if chord.bass or pitch == chord.pitch else f"{chord.symbol}/{name}"
        arranged.append(replace(
            chord, symbol=symbol, voicing=(bass, *chord.voicing[1:]),
            bass=name if chord.bass or pitch != chord.pitch else None,
        ))
        bass_names.append(name)
    return arranged, bass_names


def build_melody_start(chords):
    rows = []
    voicings = []
    previous = 72
    for index, chord in enumerate(chords, start=1):
        note_names = _chord_tone_names(chord)
        possible = [note for note in range(72, 85) if note % 12 in note_names]
        melody = min(possible, key=lambda note: (abs(note - previous), note))
        melody_name = note_names[melody % 12]
        rows.append({
            "Position": index,
            "Chord": chord.symbol,
            "Melody note": melody_name,
            "Other chord tones": ", ".join(note for note in note_names.values() if note != melody_name),
        })
        # Keep the melody at the top even when an extended chord has a high ninth.
        accompaniment = [chord.voicing[0]]
        for note in chord.voicing[1:]:
            if note % 12 != melody % 12:
                accompaniment.append(note if note < melody else melody - (melody - note) % 12)
        voicings.append([*sorted(set(accompaniment)), melody])
        previous = melody
    return rows, voicings
