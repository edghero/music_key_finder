from theory.chords import get_dominant_for_target
from theory.progression_analysis import analyze_progression, parse_progression
from theory.scales import get_note_index, spell_interval
from theory.tritone_subs import get_tritone_substitution_for_target


TRANSITION_APPROACHES = ("Direct", "Secondary dominant", "Tritone substitute")


def build_chord_transition(root, mode, chords, romans, destination, approach):
    lead = 3 if destination == 5 else 5
    symbols = [chords[0], chords[lead], chords[destination]]
    numerals = [romans[0], romans[lead], romans[destination]]
    if destination != 4:
        symbols.append(chords[4] if mode == "major" else get_dominant_for_target(root))
        numerals.append(romans[4] if mode == "major" else "V7")
    symbols.append(chords[0])
    numerals.append(romans[0])
    return _build_transition(
        parse_progression(" ".join(symbols)), numerals, f"{root} {mode}", 2, romans[destination], approach
    )


def build_custom_chord_transition(chords, key, destination, approach):
    analysis = analyze_progression(chords, key)
    numerals = [row["Roman numeral"] for row in analysis["rows"]]
    target = chords[destination]
    target_degree = analyze_progression([target], key)["rows"][0]["Roman numeral"]
    if target.suffix:
        target_degree = target_degree.removesuffix(target.suffix)
        if target.triad_quality == "Diminished":
            target_degree += "°"
    return _build_transition(chords, numerals, key.name, destination, target_degree, approach)


def _build_transition(chords, numerals, key_name, target_index, target_degree, approach):
    symbols = [chord.symbol for chord in chords]
    numerals = list(numerals)
    voicings = [list(chord.voicing) for chord in chords]
    target = chords[target_index]
    target_root = target.root
    has_slash_bass = target.bass and get_note_index(target.bass) != target.pitch

    if approach in ("Dominant", "Secondary dominant"):
        inserted = get_dominant_for_target(target_root)
        numeral = "V7" if approach == "Dominant" else f"V7/{target_degree}"
        leading_note = spell_interval(target_root, 11, 6)
        cue = f"Listen for {leading_note} rising a half step to {target_root} as you arrive on {target.symbol}."
    elif approach == "Tritone substitute":
        inserted = get_tritone_substitution_for_target(target_root)
        numeral = f"subV7/{target_degree}"
        upper_neighbor = spell_interval(target_root, 1, 1)
        if has_slash_bass:
            cue = f"{upper_neighbor} is a half step above the target root {target_root}. The arrival keeps {target.bass} in the bass."
        else:
            cue = f"Listen for the bass falling a half step from {upper_neighbor} to {target_root}."
    else:
        inserted = None
        cue = f"Listen to how {target.symbol} arrives directly from {symbols[target_index - 1]}."

    if inserted:
        chord = parse_progression(f"{inserted} {target.symbol}")[0]
        symbols.insert(target_index, inserted)
        numerals.insert(target_index, numeral)
        voicings.insert(target_index, list(chord.voicing))
        target_index += 1
    if approach in ("Dominant", "Secondary dominant"):
        preceding = voicings[target_index - 1]
        leading_midi = voicings[target_index][1] - 1
        upper_notes = [leading_midi if note % 12 == leading_midi % 12 else note for note in preceding[1:]]
        preceding[1:] = sorted(upper_notes)
    elif approach == "Tritone substitute" and not has_slash_bass:
        # Place the approach above the destination, even across the octave boundary.
        target_voicing = voicings[target_index]
        preceding = voicings[target_index - 1]
        if target_voicing[0] + 1 >= preceding[1]:
            target_voicing[0] -= 12
        preceding[0] = target_voicing[0] + 1

    return {
        "key": key_name,
        "chords": symbols,
        "numerals": numerals,
        "voicings": voicings,
        "description": cue,
        "play_label": "Play transition",
    }
