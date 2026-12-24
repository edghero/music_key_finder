from statistics import mean

import streamlit as st
import streamlit.components.v1 as components

from instruments.lyric_rehearsal import render_lyric_rehearsal
from lyrics.dataframe import lyrics_to_dataframe
from lyrics.rhymes import english_rhyme_suggestions, rhyme_rows
from lyrics.writing import (
    METERS,
    analyze_draft,
    beat_rows,
    chord_at_bar,
    parse_slots,
    parse_syllable_pitches,
    phrasing_suggestions,
    rehearsal_cues,
    section_summary,
    sinalefa_boundaries,
    spoken_word_cues,
    stressed_line_html,
    syllable_note_cues,
    syllable_pitch_tokens,
    sung_count,
    sung_syllables,
)
from theory.progression_analysis import parse_progression
from theory.scales import NOTES_SHARP


DEFAULT_LYRICS = """[Verse 1]
Dando vueltas en la cama
Con el aroma abrazado a mi piel
Las sábanas preguntan
Si repetiré lo mismo de ayer"""


def save_draft(widget_key, storage_key):
    st.session_state[storage_key] = st.session_state[widget_key]


def draft_text_area(label, widget_key, storage_key, initial="", **kwargs):
    st.session_state.setdefault(widget_key, st.session_state.get(storage_key, initial))
    return st.text_area(
        label, key=widget_key, on_change=save_draft, args=(widget_key, storage_key), **kwargs
    )


def _line_label(line):
    text = line["text"]
    return f"{line['line_number']} · {text[:75]}{'…' if len(text) > 75 else ''}"


def _line_picker(lines, label, key):
    choices = {_line_label(line): line for line in lines}
    return choices[st.selectbox(label, list(choices), key=key)]


def _render_section_comparison(lines, edits):
    summaries = section_summary(lines, edits)
    st.dataframe(summaries, width="stretch", hide_index=True)
    sections = [row["Section"] for row in summaries]
    if len(sections) < 2:
        return
    left, right = st.columns(2)
    with left:
        first = st.selectbox("First section", sections)
    with right:
        second = st.selectbox("Compare with", sections, index=1)
    left_lines = [line for line in lines if line["section"] == first]
    right_lines = [line for line in lines if line["section"] == second]
    rows = []
    for index in range(max(len(left_lines), len(right_lines))):
        a = left_lines[index] if index < len(left_lines) else None
        b = right_lines[index] if index < len(right_lines) else None
        a_count = sung_count(a, edits.get(a["id"], {})) if a else None
        b_count = sung_count(b, edits.get(b["id"], {})) if b else None
        rows.append({
            "Phrase": index + 1,
            "First line": a["text"] if a else "",
            "First syllables": a_count,
            "Compared line": b["text"] if b else "",
            "Compared syllables": b_count,
            "Difference": b_count - a_count if a_count is not None and b_count is not None else None,
        })
    st.caption("Compare corresponding phrases when the sections share a melody.")
    st.dataframe(rows, width="stretch", hide_index=True)


def _render_prosody(lines, edits):
    with st.expander("Adjust sung syllables"):
        line = _line_picker(lines, "Line to adjust", "lyric_sung_line")
        line_key = str(hash(line["id"]))
        edit = edits.get(line["id"], {})
        words = line["words"]
        options = {
            f"{index} · {words[index - 1]['word']} + {words[index]['word']}": index
            for index in sinalefa_boundaries(line)
        }
        joins = []
        if options:
            selected = st.multiselect(
                "Sinalefa joins you sing",
                list(options),
                default=[label for label, index in options.items() if index in edit.get("joins", ())],
                key="lyric_joins_" + line_key,
            )
            joins = [options[label] for label in selected]
        count = st.number_input(
            "Sung syllable count override",
            min_value=0,
            max_value=max(256, line["linguistic_syllable_count"] * 2),
            value=edit.get("count", 0),
            key="lyric_count_" + line_key,
            help="Leave at 0 to use the count derived from the marked joins.",
        )
        edits[line["id"]] = {"joins": joins, "count": count}
        st.caption(f"{line['linguistic_syllable_count']} written · {sung_count(line, edits[line['id']])} sung")

    counts = [sung_count(line, edits.get(line["id"], {})) for line in lines]
    left, middle, right = st.columns(3)
    left.metric("Lines", len(lines))
    middle.metric("Sung syllables", sum(counts))
    right.metric("Sung syllables per line", round(mean(counts), 1))
    st.caption("Bold syllables mark estimated word stress. Unknown stresses are left unmarked.")
    current = None
    for line, count in zip(lines, counts):
        if current != line["section"]:
            current = line["section"]
            st.subheader(current)
        st.markdown(
            f'<p>{stressed_line_html(line)} <small>· {count} sung</small></p>',
            unsafe_allow_html=True,
        )

    with st.expander("Compare sections"):
        _render_section_comparison(lines, edits)
    with st.expander("Detailed scans"):
        df = lyrics_to_dataframe(lines)
        df["sung_syllables"] = counts
        st.dataframe(df, width="stretch", hide_index=True)
        st.bar_chart(df.set_index("line_number")[["syllable_count", "sung_syllables"]], horizontal=True)
        chosen = _line_picker(lines, "Word details for line", "lyric_details_line")
        st.dataframe(
            [
                {"Word": word["word"], "Syllables": " – ".join(word["syllables"]),
                 "Method": word["method"], "Confidence": word["confidence"]}
                for word in chosen["words"]
            ],
            width="stretch",
            hide_index=True,
        )
    with st.expander("Structured output"):
        st.json([{name: value for name, value in line.items() if name != "id"} for line in lines])


def _apply_phrasing(span_key, slots_key, phrasing, span):
    st.session_state[span_key] = max(span, phrasing.bars)
    st.session_state[slots_key] = " ".join(map(str, phrasing.slots))


def _render_phrasing(line, units, meter, offset, span, first, span_key, slots_key, line_key):
    suggestions = phrasing_suggestions(line, units, meter, offset)
    if not suggestions:
        return
    with st.expander("Suggest a phrasing"):
        style = st.selectbox("Phrasing style", list(suggestions), key="lyric_phrasing_" + line_key)
        st.caption({
            "Conversational": "Keep syllables moving evenly, with a short pause at punctuation between words.",
            "More space": "Leave room between words to try a more deliberate delivery.",
            "Build to the last word": "Aim the last word’s stressed syllable at a strong beat and give it room to land.",
        }[style])
        phrasing = suggestions[style]
        beats, subdivisions = METERS[meter]
        per_bar = beats * subdivisions
        rows = []
        for index, (unit, slot) in enumerate(zip(units, phrasing.slots)):
            bar_offset, within_bar = divmod(slot - 1, per_bar)
            beat, subdivision = divmod(within_bar, subdivisions)
            directions = []
            if index > 0:
                previous_end = phrasing.hold_until if index - 1 == phrasing.emphasis else phrasing.slots[index - 1]
                if slot > previous_end + 1:
                    directions.append("Pause before")
            if index == phrasing.emphasis:
                directions.append(f"Hold through slot {phrasing.hold_until}")
            elif unit.stressed:
                directions.append("Word stress")
            rows.append({
                "Syllable": unit.text, "Slot": slot, "Bar": first + bar_offset,
                "Beat": str(beat + 1) if not subdivision else f"{beat + 1}.{subdivision + 1}",
                "Delivery": " · ".join(directions),
            })
        st.dataframe(rows, hide_index=True, width="stretch")
        if phrasing.bars > 8:
            st.info("This phrasing takes more than eight bars. Try another style or select a shorter line.")
        elif phrasing.bars > span:
            st.caption(f"Applying this phrasing will extend the line to {phrasing.bars} bars.")
        st.button(
            "Apply phrasing", key="apply_lyric_phrasing_" + line_key, disabled=phrasing.bars > 8,
            on_click=_apply_phrasing, args=(span_key, slots_key, phrasing, span),
        )


def _append_syllable_pitch(widget_key, pitch, count):
    pitches = syllable_pitch_tokens(st.session_state[widget_key])
    if len(pitches) < count:
        st.session_state[widget_key] = " ".join([*pitches, pitch])


def _undo_syllable_pitch(widget_key):
    pitches = syllable_pitch_tokens(st.session_state[widget_key])
    st.session_state[widget_key] = " ".join(pitches[:-1])


def _render_pitch_buttons(units, widget_key, line_key):
    entered = len(syllable_pitch_tokens(st.session_state[widget_key]))
    complete = entered >= len(units)
    octave = st.selectbox("Note picker octave", range(-1, 10), index=5, key="lyric_pitch_octave_" + line_key)
    if not complete:
        st.caption(f"Next syllable · {entered + 1} of {len(units)} · {units[entered].text}")
    elif entered == len(units):
        st.caption(f"{entered} of {len(units)} syllables assigned")

    # Use two compact rows for the chromatic pitches, then Rest and Undo.
    columns = st.columns(7)
    for index, note in enumerate(NOTES_SHARP):
        pitch = f"{note}{octave}"
        columns[index % len(columns)].button(
            pitch, key=f"lyric_pick_{line_key}_{note}", width="stretch",
            disabled=complete or 12 * (octave + 1) + index > 127,
            on_click=_append_syllable_pitch, args=(widget_key, pitch, len(units)),
        )
    columns[-2].button(
        "Rest", key="lyric_pitch_rest_" + line_key, width="stretch", disabled=complete,
        on_click=_append_syllable_pitch, args=(widget_key, "-", len(units)),
    )
    columns[-1].button(
        "Undo", key="lyric_pitch_undo_" + line_key, width="stretch", disabled=entered == 0,
        on_click=_undo_syllable_pitch, args=(widget_key,),
    )


def _render_syllable_notes(units, slots, seconds_per_slot, line_key):
    if not units:
        return []
    drafts = st.session_state.setdefault("lyric_pitch_drafts", {})
    draft = drafts.setdefault(line_key, {})
    with st.expander("Syllable notes", expanded=True):
        mode = st.radio(
            "Pitch source", ["Single reference pitch", "One pitch per syllable"],
            index=draft.get("mode", 0), key="lyric_pitch_mode_" + line_key, horizontal=True,
        )
        is_reference = mode == "Single reference pitch"
        draft["mode"] = 0 if is_reference else 1
        field = "reference" if is_reference else "pitches"
        label = "Reference pitch" if is_reference else "Pitches in syllable order"
        widget_key = f"lyric_{field}_{line_key}"
        st.session_state.setdefault(widget_key, draft.get(field, "C4" if is_reference else ""))
        if not is_reference:
            _render_pitch_buttons(units, widget_key, line_key)
        text = st.text_input(
            label, key=widget_key,
            help="Include the octave, as in C4 or Bb3. Separate pitches with spaces and use a dash for a rest.",
        )
        draft[field] = text
        if not is_reference:
            st.caption("Syllable order: " + " · ".join(unit.text for unit in units))
        if not text.strip():
            return []
        if not is_reference and len(syllable_pitch_tokens(text)) < len(units):
            return []
        try:
            pitches = parse_syllable_pitches(text, 1 if is_reference else len(units))
        except ValueError as error:
            st.warning(str(error))
            return []
        if is_reference:
            pitches = pitches * len(units)
        return syllable_note_cues(pitches, slots, seconds_per_slot)


def _render_chords_and_beats(lines, edits, analyzer_progression):
    chord_col, timing_col = st.columns([2, 1])
    with chord_col:
        if st.button("Copy from Analyze My Progression"):
            st.session_state.lyric_chord_draft = analyzer_progression
            st.session_state.lyric_chord_editor = analyzer_progression
        text = draft_text_area(
            "Chord chart", "lyric_chord_editor", "lyric_chord_draft",
            placeholder="Enter chord symbols separated by spaces or dashes",
            height=80, max_chars=512,
        )
        instrument = st.selectbox("Rehearsal instrument", ["Piano", "Acoustic guitar"])
    with timing_col:
        meter = st.selectbox("Meter", list(METERS), index=2)
        tempo = st.number_input("Tempo in beats per minute", min_value=40, max_value=240, value=96)
        bars_per_chord = st.number_input("Bars per chord", min_value=1, max_value=8, value=1)
        repeat = st.checkbox("Repeat chart across the lyrics", value=True)
        if meter == "6/8":
            st.caption("6/8 uses two dotted-quarter beats per bar.")

    chords = []
    if text.strip():
        try:
            chords = parse_progression(text)
        except ValueError as error:
            st.warning(str(error))

    line = _line_picker(lines, "Align a lyric line", "lyric_alignment_line")
    edit = edits.get(line["id"], {})
    units = sung_syllables(line, edit.get("joins", ()))
    placements = st.session_state.setdefault("lyric_placements", {})
    placement = placements.get(line["id"], {})
    line_key = str(hash(line["id"]))
    span_key = "lyric_span_" + line_key
    slots_key = "lyric_slots_" + line_key
    st.session_state.setdefault(span_key, placement.get("span", 1))
    st.session_state.setdefault(slots_key, placement.get("slots", ""))
    start_col, span_col, offset_col = st.columns(3)
    with start_col:
        first = st.number_input("Start bar", min_value=1, max_value=max(128, len(lines)),
                                value=placement.get("bar", lines.index(line) + 1), key="lyric_bar_" + line_key)
    with span_col:
        span = st.number_input("Bars for this line", min_value=1, max_value=8, key=span_key)
    with offset_col:
        beats, subdivisions = METERS[meter]
        offset = st.number_input("First subdivision", min_value=1, max_value=beats * subdivisions,
                                 value=min(placement.get("offset", 1), beats * subdivisions),
                                 key=f"lyric_offset_{meter}_{line_key}")
    _render_phrasing(line, units, meter, offset, span, first, span_key, slots_key, line_key)
    custom = st.text_input(
        "Custom syllable slots",
        key=slots_key,
        help="Enter one subdivision number per written or joined syllable. Skip or reuse numbers to leave space or group syllables.",
    )
    placements[line["id"]] = {"bar": first, "span": span, "offset": offset, "slots": custom}
    if edit.get("count") and edit["count"] != len(units):
        st.caption("Your sung count is used in section comparisons. The grid places the marked syllables and joins.")
    try:
        slots = parse_slots(custom, len(units), offset)
    except ValueError as error:
        st.warning(str(error))
        return

    rows = beat_rows(units, slots, meter, first, span, chords, bars_per_chord, repeat)
    playable_slots = beats * subdivisions * span
    if max(slots, default=0) > playable_slots:
        st.info("Some syllables spill past this line’s bars. Extend the line or move those syllables.")
    st.dataframe(rows, width="stretch", hide_index=True)
    seconds_per_beat = 60 / tempo
    seconds_per_slot = seconds_per_beat / subdivisions
    pitches = _render_syllable_notes(units, slots, seconds_per_slot, line_key)
    cues = rehearsal_cues(chords, first, span, bars_per_chord, repeat, seconds_per_beat * beats)
    word_cues = spoken_word_cues(line, units, slots)
    if word_cues:
        with st.expander("Word timing for a spoken take"):
            first_slot = word_cues[0]["slot"]
            st.caption("Use these cues to record the whole words, then load the take below. The first word is time zero in the recording.")
            st.dataframe(
                [{"Slot": cue["slot"], "Seconds into take": round((cue["slot"] - first_slot) * seconds_per_slot, 3),
                  "Words": cue["text"]} for cue in word_cues],
                width="stretch", hide_index=True,
            )
    if cues or word_cues or pitches:
        components.html(
            render_lyric_rehearsal(
                rows, cues,
                "piano" if instrument == "Piano" else "guitar", seconds_per_slot,
                voice_start=(word_cues[0]["slot"] - 1) * seconds_per_slot if word_cues else None,
                pitches=pitches,
            ),
            height=255 if word_cues else 150,
            scrolling=True,
        )
    if chords and not cues:
        st.info("The chart ends before this line. Add chords or turn on chart repetition to hear it.")
    elif not chords:
        st.caption("Add a chord chart to hear piano or guitar with this line.")

    with st.expander("Lyric and chord chart"):
        chart = []
        for index, lyric in enumerate(lines, start=1):
            settings = placements.get(lyric["id"], {})
            bar = settings.get("bar", index)
            symbols = [chord_at_bar(chords, position, bars_per_chord, repeat)
                       for position in range(bar, bar + settings.get("span", 1))]
            chart.append({"Section": lyric["section"], "Lyric": lyric["text"], "Start bar": bar,
                          "Chords by bar": " | ".join(chord.symbol if chord else "—" for chord in symbols)})
        st.dataframe(chart, width="stretch", hide_index=True)


def _render_rhymes(lines):
    spanish_style = "Full rhyme"
    if any(line["language"] == "es" for line in lines):
        spanish_style = st.radio("Spanish rhyme type", ["Full rhyme", "Vowel rhyme"], horizontal=True)
        st.caption("Spanish rhyme estimates use the stressed vowel and the sounds that follow.")
    rows = rhyme_rows(lines, spanish_style)
    if not rows:
        st.info("Enter words at the ends of your lines to see rhyme groups.")
        return
    st.dataframe(rows, width="stretch", hide_index=True)
    english = list(dict.fromkeys(row["Ending"].lower() for row in rows if row["Language"] == "en"))
    if english:
        word = st.selectbox("English ending to explore", english)
        perfect, near = english_rhyme_suggestions(word)
        if perfect:
            st.markdown("**Full rhymes** · " + ", ".join(perfect))
        if near:
            st.markdown("**Near rhymes** · " + ", ".join(near))
        if not perfect and not near:
            st.caption("The pronunciation dictionary has no rhyme suggestions for this ending.")


def render_lyrics_workspace(analyzer_progression):
    draft_col, options_col = st.columns([3, 1])
    with draft_col:
        text = draft_text_area(
            "Lyrics", "lyric_draft_editor", "lyric_draft", DEFAULT_LYRICS,
            height=220, max_chars=12000, help="Use headings like [Verse 1], [Chorus], or [Bridge] on their own lines.",
        )
    with options_col:
        language = st.selectbox("Language", ["Auto", "Spanish", "English"], index=1)
    lines = analyze_draft(text, {"Auto": None, "Spanish": "es", "English": "en"}[language])
    if not lines:
        st.info("Enter a lyric line to see its phrasing and rhyme.")
        return
    edits = st.session_state.setdefault("lyric_sung_edits", {})
    draft, rhythm, rhymes = st.tabs(["Draft & Prosody", "Chords & Beats", "Rhymes"])
    with draft:
        _render_prosody(lines, edits)
    with rhythm:
        _render_chords_and_beats(lines, edits, analyzer_progression)
    with rhymes:
        _render_rhymes(lines)
