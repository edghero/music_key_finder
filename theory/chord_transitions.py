from theory.chords import get_dominant_for_target
from theory.progression_analysis import analyze_progression, parse_progression
from theory.scales import get_note_index, spell_interval
from theory.tritone_subs import get_tritone_substitution_for_target


TRANSITION_APPROACHES = ("Direct", "Secondary dominant", "Tritone substitute")
PLAGAL_APPROACHES = ("Major plagal (IV)", "Minor plagal (iv)")


def custom_transition_approaches(target, key):
    dominant = "Dominant" if target.pitch == get_note_index(key.root) else "Secondary dominant"
    approaches = ("Direct", dominant, "Tritone substitute")
    if target.triad_quality in ("Major", "Minor"):
        approaches += ("Leading-tone diminished", *PLAGAL_APPROACHES)
        if target.triad_quality == "Minor":
            approaches += ("Modal ♭VII7", "Jazz iiø7–V7–i")
        else:
            approaches += ("Backdoor dominant", "Backdoor ii–V", "Jazz ii7–V7–I")
    return approaches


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
    return _build_transition(
        chords, numerals, key.name, destination, target_degree, approach,
        is_home=target.pitch == get_note_index(key.root),
    )


def _approach_chords(approach, target, target_degree, is_home, previous_symbol):
    root = target.root
    applied = "" if is_home else f"/{target_degree}"
    if approach == "Direct":
        return [], [], f"Listen to how {target.symbol} arrives directly from {previous_symbol}."
    if approach in ("Dominant", "Secondary dominant"):
        numeral = "V7" if approach == "Dominant" else f"V7/{target_degree}"
        leading_note = spell_interval(root, 11, 6)
        cue = f"Listen for {leading_note} rising a half step to {root} as you arrive on {target.symbol}."
        return [get_dominant_for_target(root)], [numeral], cue
    if approach == "Tritone substitute":
        upper_neighbor = spell_interval(root, 1, 1)
        if target.bass and get_note_index(target.bass) != target.pitch:
            cue = f"{upper_neighbor} is a half step above the target root {root}. The arrival keeps {target.bass} in the bass."
        else:
            cue = f"Listen for the bass falling a half step from {upper_neighbor} to {root}."
        return [get_tritone_substitution_for_target(root)], [f"subV7/{target_degree}"], cue
    if approach == "Leading-tone diminished":
        leading_note = spell_interval(root, 11, 6)
        return [leading_note + "dim7"], [f"vii°7{applied}"], (
            f"The root of the diminished seventh, {leading_note}, sits a half step below {root}."
        )
    if approach in PLAGAL_APPROACHES:
        subdominant = spell_interval(root, 5, 3)
        minor = approach == "Minor plagal (iv)"
        chord = subdominant + ("m" if minor else "")
        numeral = "iv" if minor else "IV"
        return [chord], [numeral + applied], f"{chord} approaches {target.symbol} from its subdominant. The chords share {root}."
    if approach in ("Backdoor dominant", "Backdoor ii–V", "Modal ♭VII7"):
        flat_seventh = spell_interval(root, 10, 6)
        backdoor = flat_seventh + "7"
        if approach == "Backdoor ii–V":
            subdominant = spell_interval(root, 5, 3) + "m7"
            return [subdominant, backdoor], [f"iv7{applied}", f"♭VII7{applied}"], (
                f"{subdominant} sets up {backdoor}, whose root rises a whole step to {root}."
            )
        cue = f"The root of {backdoor} rises a whole step to {root}."
        return [backdoor], [f"♭VII7{applied}"], cue
    if approach in ("Jazz ii7–V7–I", "Jazz iiø7–V7–i"):
        minor = target.triad_quality == "Minor"
        two = spell_interval(root, 2, 1) + ("m7b5" if minor else "m7")
        five = get_dominant_for_target(root)
        two_numeral = "iiø7" if minor else "ii7"
        return [two, five], [two_numeral + applied, f"V7{applied}"], (
            f"{two} sets up {five}. Listen for the roots moving by fifths into {target.symbol}."
        )
    raise ValueError(f"Unknown transition approach {approach!r}.")


def _build_transition(chords, numerals, key_name, target_index, target_degree, approach, is_home=False):
    symbols = [chord.symbol for chord in chords]
    numerals = list(numerals)
    voicings = [list(chord.voicing) for chord in chords]
    target = chords[target_index]
    has_slash_bass = target.bass and get_note_index(target.bass) != target.pitch

    inserted, codes, cue = _approach_chords(approach, target, target_degree, is_home, symbols[target_index - 1])
    if inserted:
        preparation = parse_progression(" ".join([*inserted, target.symbol]))[:-1]
        symbols[target_index:target_index] = inserted
        numerals[target_index:target_index] = codes
        voicings[target_index:target_index] = [list(chord.voicing) for chord in preparation]
        target_index += len(inserted)
    if approach in ("Dominant", "Secondary dominant", "Jazz ii7–V7–I", "Jazz iiø7–V7–i"):
        preceding = voicings[target_index - 1]
        leading_midi = voicings[target_index][1] - 1
        upper_notes = [leading_midi if note % 12 == leading_midi % 12 else note for note in preceding[1:]]
        preceding[1:] = sorted(upper_notes)
    elif approach == "Leading-tone diminished" and not has_slash_bass:
        voicings[target_index - 1][0] = voicings[target_index][0] - 1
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
