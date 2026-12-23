import re

from theory.chords import ROMAN_DEGREES, build_chord_finder_result
from theory.scales import SCALE_MODES, get_note_index, spell_interval


PROGRESSION_MOODS = ("Happy", "Sad", "Melancholic", "Eerie", "Hopeful", "Dreamy", "Suspenseful", "Epic")

MINOR_LINE_CLICHE = "i i(maj7) i7 i6"
ROMAN_CHORD = re.compile(r"(♭?)([IViv]+)(.*)")
PROGRESSION_EXTENSIONS = {
    "": "Triad",
    "°": "Triad",
    "6": "6th",
    "7": "7th",
    "maj7": "Major 7th",
    "(maj7)": "Major 7th",
    "add9": "add9",
}

# Roman-numeral accidentals are relative to the parallel major scale.
MOOD_PROGRESSIONS = (
    ("major", ("Happy",), "I IV V I", "The dominant builds tension and the final chord brings you back home."),
    ("minor", ("Sad",), "i iv V7 i", "The minor opening leads to a dominant seventh that pulls back to the tonic."),
    ("major", ("Melancholic",), "I iii vi iv", "The final minor iv comes from the parallel minor and darkens the major-key loop."),
    ("minor", ("Eerie",), "i ♭II i", "The bass rises by a half step to the ♭II chord, then slips back to the tonic."),
    ("major", ("Happy", "Melancholic"), "I V vi IV", "The minor vi adds a softer turn before the loop returns to major."),
    ("minor", ("Sad", "Eerie", "Epic"), "i ♭VII ♭VI V", "The bass descends toward the major V, where the progression pauses without resolving."),
    ("minor", ("Sad", "Melancholic"), "i ♭VI iv i", "The major ♭VI briefly brightens the sound before the minor iv leads home."),
    ("major", ("Happy",), "ii V I", "The roots move by fifths and land on a major tonic."),
    ("minor", ("Eerie",), "i vii° i", "The diminished chord builds tension just a half step below the tonic."),
    ("major", ("Happy",), "I vi ii V", "The last three roots move by descending fifths, giving the loop momentum."),
    ("major", ("Happy",), "I IV vi V", "The minor vi softens the middle before the major V lifts the energy."),
    ("minor", ("Sad",), "i ♭III ♭VI iv", "Two major chords briefly brighten the middle before the minor iv settles the phrase."),
    ("minor", ("Sad",), "i V7 ♭VI iv", "The dominant seventh points home, but ♭VI redirects the progression."),
    ("major", ("Melancholic",), "I V ii iv", "The borrowed minor iv gives the return to the major tonic a bittersweet color."),
    ("minor", ("Melancholic",), "i ♭III ♭VII iv", "The major chords open up the middle before iv brings back the minor color."),
    ("minor", ("Eerie",), "i ♭II V7 i", "The bass rises a half step to ♭II before the dominant seventh brings you back to the tonic."),
    ("minor", ("Eerie",), MINOR_LINE_CLICHE, "Listen for the top note falling in half steps while the bass stays on the tonic."),
    ("major", ("Hopeful",), "vi IV I V", "The minor opening gives way to the major tonic and ends with forward motion."),
    ("major", ("Hopeful",), "I ii IV V", "The move from ii through IV builds toward an open ending on V."),
    ("major", ("Dreamy",), "Imaj7 IVmaj7", "The major sevenths add gentle tension while the harmony alternates between two chords."),
    ("major", ("Dreamy",), "Iadd9 IVmaj7 Iadd9", "The added ninth colors the tonic, and the IVmaj7 answers with a softer tension."),
    ("minor", ("Suspenseful",), "i iv V7", "The progression stops on the dominant seventh just before the expected return home."),
    ("minor", ("Suspenseful",), "i ♭VI ii° V7", "The diminished ii chord tightens the tension before the open ending on V7."),
    ("minor", ("Epic",), "i ♭VI ♭III ♭VII", "Three successive major chords broaden the sound after the minor opening."),
)


def build_mood_progression_examples(root, mood):
    examples = []
    for mode, moods, formula, description in MOOD_PROGRESSIONS:
        if mood not in moods:
            continue
        numerals = formula.split()
        chords = [_build_progression_chord(root, numeral) for numeral in numerals]
        voicings = [chord["voicing"] for chord in chords]
        if formula == MINOR_LINE_CLICHE:
            voicings[0].append(voicings[0][1] + 12)
        if mood == "Epic":
            for voicing in voicings:
                voicing.append(voicing.pop(1) + 12)
        examples.append(
            {
                "key": f"{root} {mode}",
                "numerals": numerals,
                "chords": [chord["symbol"] for chord in chords],
                "voicings": voicings,
                "description": description,
            }
        )
    return examples


def _build_progression_chord(tonic, numeral):
    accidental, degree_name, suffix = ROMAN_CHORD.fullmatch(numeral).groups()
    degree = ROMAN_DEGREES.index(degree_name.upper())
    semitones, letter_steps, _ = SCALE_MODES["Major"][degree]
    alteration = -1 if accidental else 0
    root = spell_interval(tonic, semitones + alteration, letter_steps)

    if suffix == "°":
        quality = "Diminished"
    elif suffix == "7" and degree_name.isupper():
        quality = "Dominant"
    else:
        quality = "Major" if degree_name.isupper() else "Minor"

    chord = build_chord_finder_result(root, quality, PROGRESSION_EXTENSIONS[suffix])
    if suffix == "(maj7)":
        chord["symbol"] = f"{root}m(maj7)"
    root_pitch = get_note_index(root)
    upper_notes = [60 + root_pitch + (get_note_index(tone) - root_pitch) % 12 for tone in chord["tones"]]
    if suffix == "add9":
        upper_notes[-1] += 12
    chord["voicing"] = [48 + root_pitch, *upper_notes]
    return chord
