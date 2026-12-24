from collections import Counter
from dataclasses import dataclass
from html import escape
import re
from statistics import median

from lyrics.analyzer import WORD_RE, add_density_diagnostics, analyze_line
from lyrics.spanish import ends_with_vowel_sound, starts_with_vowel_sound
from theory.scales import NATURAL_NOTE_INDEX


SECTION = re.compile(r"\[([^\[\]]+)\]")
METERS = {"2/4": (2, 2), "3/4": (3, 2), "4/4": (4, 2), "6/8": (2, 3)}


@dataclass(frozen=True)
class Syllable:
    text: str
    stressed: bool
    word_indices: tuple = ()


@dataclass(frozen=True)
class Phrasing:
    slots: tuple
    bars: int
    emphasis: int = -1
    hold_until: int = 0


def analyze_draft(text, language):
    section = "Draft"
    instances = Counter()
    rows = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        header = SECTION.fullmatch(line)
        if header and header[1].strip():
            section = header[1].strip()
            continue
        row = analyze_line(line, language, line_number=number, section=section)
        instances[(section, line)] += 1
        row["id"] = (section, line, instances[(section, line)])
        rows.append(row)
    return add_density_diagnostics(rows)


def sinalefa_boundaries(line):
    if line["language"] != "es":
        return []
    matches = list(WORD_RE.finditer(line["text"]))
    words = line["words"]
    return [
        index for index, (left, right) in enumerate(zip(words, words[1:]), start=1)
        if left["syllables"] and right["syllables"]
        and line["text"][matches[index - 1].end():matches[index].start()].isspace()
        and ends_with_vowel_sound(left["word"]) and starts_with_vowel_sound(right["word"])
    ]


def word_syllables(word, original=None, word_indices=()):
    chunks = word["syllables"]
    original = original if original is not None else word["word"]
    if len(original) != sum(map(len, chunks)):
        original = "".join(chunks)
    result = []
    offset = 0
    for index, chunk in enumerate(chunks):
        text = original[offset:offset + len(chunk)]
        stressed = word["confidence"] != "low" and (
            index == word["stress_index"]
            or (index < len(word["stress_pattern"]) and word["stress_pattern"][index] == "2")
        )
        result.append(Syllable(text, stressed, word_indices))
        offset += len(chunk)
    return result


def stressed_line_html(line):
    spans = []
    end = 0
    for match, word in zip(WORD_RE.finditer(line["text"]), line["words"]):
        spans.append(escape(line["text"][end:match.start()]))
        syllables = word_syllables(word, match[0])
        if "".join(unit.text for unit in syllables) == match[0]:
            spans.extend(f"<strong>{escape(unit.text)}</strong>" if unit.stressed else escape(unit.text)
                         for unit in syllables)
        else:
            spans.append(escape(match[0]))
        end = match.end()
    spans.append(escape(line["text"][end:]))
    return "".join(spans)


def sung_syllables(line, joins=()):
    units = []
    selected = set(joins) & set(sinalefa_boundaries(line))
    for index, word in enumerate(line["words"]):
        parts = word_syllables(word, word_indices=(index,))
        if index in selected and units and parts:
            previous = units.pop()
            first = parts[0]
            units.append(Syllable(
                f"{previous.text}‿{first.text}",
                previous.stressed or first.stressed,
                previous.word_indices + first.word_indices,
            ))
            parts = parts[1:]
        units.extend(parts)
    return units


def sung_count(line, edit):
    return edit.get("count") or len(sung_syllables(line, edit.get("joins", ())))


def section_summary(lines, edits):
    counts = {}
    for line in lines:
        counts.setdefault(line["section"], []).append(sung_count(line, edits.get(line["id"], {})))
    return [
        {"Section": section, "Lines": len(values), "Typical syllables": median(values),
         "Shortest": min(values), "Longest": max(values)}
        for section, values in counts.items()
    ]


def parse_slots(text, count, offset=1):
    if not text.strip():
        return list(range(offset, offset + count))
    parts = re.split(r"[\s,]+", text.strip())
    if any(not part.isascii() or not part.isdigit() or len(part) > 3 for part in parts):
        raise ValueError("Enter slot numbers separated by commas or spaces.")
    slots = [int(part) for part in parts]
    if len(slots) != count or slots != sorted(slots) or min(slots, default=0) < 1:
        raise ValueError(f"Enter {count} slot numbers in order, starting at 1 or higher.")
    return slots


def phrasing_suggestions(line, units, meter, offset=1):
    if not units:
        return {}

    beats, subdivisions = METERS[meter]
    per_bar = beats * subdivisions
    words = list(WORD_RE.finditer(line["text"]))
    last_word = units[-1].word_indices[-1]
    emphasis = next(
        (index for index in reversed(range(len(units)))
         if last_word in units[index].word_indices and units[index].stressed),
        len(units) - 1,
    )
    word_breaks = set()
    punctuation_breaks = set()
    for index, (left, right) in enumerate(zip(units, units[1:]), start=1):
        left_word = left.word_indices[-1]
        right_word = right.word_indices[0]
        if left_word != right_word:
            word_breaks.add(index)
            gap = line["text"][words[left_word].end():words[right_word].start()]
            if any(char in ",;:.!?…—–" for char in gap):
                punctuation_breaks.add(index)

    suggestions = {}
    for style in ("Conversational", "More space", "Build to the last word"):
        cursor = offset
        slots = []
        for index in range(len(units)):
            cursor += int(index in punctuation_breaks)
            if style == "More space":
                cursor += int(index in word_breaks)
            if style == "Build to the last word" and index == emphasis and index > 0:
                # Land on a new bar or, in 4/4, its secondary accent on beat three.
                accent_spacing = per_bar // 2 if meter == "4/4" else per_bar
                cursor += (1 - cursor) % accent_spacing
            slots.append(cursor)
            cursor += subdivisions if style == "Build to the last word" and index == emphasis else 1
        end_slot = cursor - 1
        bars = (end_slot + per_bar - 1) // per_bar
        if style == "Build to the last word":
            suggestions[style] = Phrasing(tuple(slots), bars, emphasis, slots[emphasis] + subdivisions - 1)
        else:
            suggestions[style] = Phrasing(tuple(slots), bars)
    return suggestions


def spoken_word_cues(line, units, slots):
    """Map whole words to their first syllable's slot, keeping punctuation."""
    starts = {}
    for unit, slot in zip(units, slots):
        for index in unit.word_indices:
            starts.setdefault(index, slot)

    text = line["text"]
    words = list(WORD_RE.finditer(text))
    cues = {}
    for index, word in enumerate(words):
        if index in starts:
            start = word.start() if index else 0
            end = words[index + 1].start() if index + 1 < len(words) else len(text)
            cues.setdefault(starts[index], []).append(text[start:end])
    return [{"slot": slot, "text": "".join(parts).strip()} for slot, parts in cues.items()]


def syllable_pitch_tokens(text):
    return re.split(r"[\s,]+", text.strip()) if text.strip() else []


def parse_syllable_pitches(text, count):
    tokens = syllable_pitch_tokens(text)
    if len(tokens) != count:
        raise ValueError(f"Enter {count} pitches or rests, in syllable order.")

    pitches = []
    for token in tokens:
        if token == "-":
            pitches.append((token, None))
            continue
        note = re.fullmatch(r"([A-Ga-g])([#b♯♭]?)(-?\d)", token)
        if not note:
            raise ValueError(f"Enter a pitch with an octave, such as C4 or Bb3. Check {token!r}.")
        letter, accidental, octave = note.groups()
        letter = letter.upper()
        adjustment = int(accidental in ("#", "♯")) - int(accidental in ("b", "♭"))
        pitch = (int(octave) + 1) * 12 + NATURAL_NOTE_INDEX[letter] + adjustment
        if not 0 <= pitch <= 127:
            raise ValueError(f"{token!r} is outside the playable pitch range.")
        pitches.append((letter + accidental + octave, pitch))
    return pitches


def syllable_note_cues(pitches, slots, seconds_per_slot):
    counts = Counter(slots)
    positions = Counter()
    cues = []
    for (label, pitch), slot in zip(pitches, slots):
        position = positions[slot]
        spacing = seconds_per_slot / counts[slot]
        cues.append({
            "label": label, "slot": slot, "position": position,
            "notes": [pitch] if pitch is not None else [],
            "offset": (slot - 1) * seconds_per_slot + position * spacing,
            "duration": min(0.4, spacing * 0.88),
        })
        positions[slot] += 1
    return cues


def chord_at_bar(chords, bar, bars_per_chord, repeat):
    index = (bar - 1) // bars_per_chord
    if not chords or (not repeat and index >= len(chords)):
        return None
    return chords[index % len(chords)]


def rehearsal_cues(chords, first_bar, span, bars_per_chord, repeat, seconds_per_bar):
    cues = []
    for offset in range(span):
        bar = first_bar + offset
        position = (bar - 1) % bars_per_chord
        chord = chord_at_bar(chords, bar, bars_per_chord, repeat)
        if chord and (offset == 0 or position == 0):
            length = min(span - offset, bars_per_chord - position)
            cues.append({
                "notes": chord.voicing,
                "offset": offset * seconds_per_bar,
                "duration": length * seconds_per_bar - 0.08,
            })
    return cues


def beat_rows(units, slots, meter, first_bar, span, chords, bars_per_chord, repeat):
    beats, subdivisions = METERS[meter]
    per_bar = beats * subdivisions
    placed = {}
    for unit, slot in zip(units, slots):
        placed.setdefault(slot, []).append(unit)
    rows = []
    for index in range(max(span * per_bar, max(slots, default=0))):
        bar = first_bar + index // per_bar
        offset = index % per_bar
        beat, subdivision = divmod(offset, subdivisions)
        strong = subdivision == 0 and (beat == 0 or (meter == "4/4" and beat == 2))
        bar_chord = chord_at_bar(chords, bar, bars_per_chord, repeat)
        syllables = placed.get(index + 1, [])
        note = ""
        if index >= span * per_bar:
            note = "Beyond line’s bars"
        elif any(unit.stressed for unit in syllables) and not strong:
            note = "Stress off a strong beat"
        elif len(syllables) > 1:
            note = "Shared slot"
        rows.append({
            "Slot": index + 1, "Bar": bar,
            "Beat": str(beat + 1) if not subdivision else f"{beat + 1}.{subdivision + 1}",
            "Chord": bar_chord.symbol if bar_chord else "",
            "Syllables": " / ".join(unit.text for unit in syllables),
            "Check": note,
        })
    return rows
