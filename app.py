import streamlit as st
import streamlit.components.v1 as components

from lyrics import analyze_lyrics, lyrics_to_dataframe
from instruments.chord_picker import render_chord_picker_html
from instruments.guitar import POSITION_COLORS, render_fretboard_html
from instruments.piano import render_keyboard_html
from instruments.progression_player import render_progression_player_html
from instruments.scale_player import render_scale_player_html
from instruments.scale_positions import build_fretboard_positions
from theory.chord_colors import build_chord_colors, build_color_example, chord_color_choices, describe_melody_note
from theory.chord_transitions import TRANSITION_APPROACHES, build_chord_transition, build_custom_chord_transition
from theory.chords import (
    MAJOR_CHORDS,
    MAJOR_ROMAN,
    MINOR_CHORDS,
    MINOR_ROMAN,
    build_altered_dominant_rows,
    build_chord_finder_result,
    build_chords,
    build_extended_chord_rows,
    build_scale_chord_rows,
    get_chord_extension_names,
    get_chord_quality_names,
    get_secondary_dominants,
)
from theory.mood_progressions import PROGRESSION_MOODS, build_mood_progression_examples
from theory.modal_borrowing import build_borrowed_example, build_borrowing_catalog, matching_borrowed_sources
from theory.progression_analysis import Key, analyze_progression, parse_progression, suggest_progression_keys
from theory.progressions import MAJOR_PROGRESSIONS, MINOR_PROGRESSIONS, build_progression_rows
from theory.scales import (
    MAJOR_PATTERN,
    MINOR_PATTERN,
    build_scale_finder_result,
    build_scale,
    choose_note_system,
    get_note_index,
    get_relative_key,
    get_scale_mode_names,
)
from theory.songwriting import ENDING_GOALS, build_endings, build_melody_start, smooth_bass_line
from theory.tritone_subs import get_tritone_substitution_for_target
from theory.utils import format_sequence

ROOT_OPTIONS = [
    "C",
    "C#",
    "Db",
    "D",
    "D#",
    "Eb",
    "E",
    "F",
    "F#",
    "Gb",
    "G",
    "G#",
    "Ab",
    "A",
    "A#",
    "Bb",
    "B",
]
DEFAULT_ANALYSIS_PROGRESSION = "C – G – Am – Fm – C"


def get_mode_data(mode):
    if mode == "major":
        return MAJOR_PATTERN, MAJOR_CHORDS, MAJOR_ROMAN, MAJOR_PROGRESSIONS
    return MINOR_PATTERN, MINOR_CHORDS, MINOR_ROMAN, MINOR_PROGRESSIONS


def build_secondary_dominant_rows(scale, root):
    notes_system = choose_note_system(root)
    secondary_dominants = get_secondary_dominants(scale, notes_system)
    rows = []

    for target, dominant in secondary_dominants.items():
        rows.append(
            {
                "Target": target,
                "Secondary Dominant": f"{dominant}7",
                "Tritone Substitute": get_tritone_substitution_for_target(target, notes_system),
            }
        )

    return rows


def render_lyrics_section():
    st.subheader("Lyric Syllable & Prosody Analyzer")

    default_lyrics = """Dando vueltas en la cama
Con el aroma abrazado a mi piel
Las sábanas preguntan
Si repetiré lo mismo de ayer"""

    input_col, options_col = st.columns([2, 1])
    with input_col:
        lyrics_text = st.text_area("Lyrics", value=default_lyrics, height=220)
    with options_col:
        language_choice = st.selectbox("Language", ["Auto", "Spanish", "English"], index=1)
        show_word_details = st.toggle("Show word-level details", value=True)

    language_map = {"Auto": None, "Spanish": "es", "English": "en"}
    results = analyze_lyrics(lyrics_text, language=language_map[language_choice])
    df = lyrics_to_dataframe(results)

    if df.empty:
        st.info("Enter at least one lyric line to analyze.")
        return

    metric_col_1, metric_col_2, metric_col_3 = st.columns(3)
    with metric_col_1:
        st.metric("Lines", len(results))
    with metric_col_2:
        st.metric("Total syllables", int(df["syllable_count"].sum()))
    with metric_col_3:
        st.metric("Average syllables / line", round(float(df["syllable_count"].mean()), 2))

    st.dataframe(df, width="stretch", hide_index=True)

    chart_data = df.set_index("text")[["syllable_count"]]
    st.bar_chart(chart_data, horizontal=True)

    if show_word_details:
        for line in results:
            title = f"Line {line['line_number']}: {line['text']}"
            if line.get("section"):
                title = f"{line['section']} - {title}"
            with st.expander(title):
                word_rows = []
                for word in line["words"]:
                    word_rows.append(
                        {
                            "word": word["word"],
                            "syllables": "-".join(word["syllables"]),
                            "syllable_count": word["syllable_count"],
                            "stress_index": word["stress_index"],
                            "method": word["method"],
                            "confidence": word["confidence"],
                        }
                    )
                st.dataframe(word_rows, width="stretch", hide_index=True)
                if line.get("sinalefa_candidates"):
                    st.caption(f"Sinalefa candidates: {line['sinalefa_candidates']}")

    with st.expander("Structured output"):
        st.json(results)


def show_key_summary(root, mode, scale, chords, relative_key):
    st.subheader(f"{root} {mode}")

    scale_col, relative_col, chord_col = st.columns(3)
    with scale_col:
        st.metric("Scale tones", len(scale))
    with relative_col:
        st.metric("Relative key", relative_key)
    with chord_col:
        st.metric("Diatonic chords", len(chords))

    st.info(format_sequence(scale))


def sync_scale_selection():
    st.session_state.scale_root = st.session_state.key_root
    st.session_state.scale_mode = "Major" if st.session_state.key_mode == "major" else "Natural Minor"


def render_chord_builder(root):
    finder_col_1, finder_col_2, finder_col_3 = st.columns(3)
    with finder_col_1:
        chord_root = st.selectbox("Root", ROOT_OPTIONS, index=ROOT_OPTIONS.index(root))
    with finder_col_2:
        chord_quality = st.selectbox("Mode", get_chord_quality_names())
    with finder_col_3:
        chord_extension = st.selectbox("Extended / Altered", get_chord_extension_names())

    chord_result = build_chord_finder_result(chord_root, chord_quality, chord_extension)
    st.subheader(chord_result["symbol"])
    st.dataframe(chord_result["rows"], width="stretch", hide_index=True)
    st.markdown(
        render_keyboard_html(chord_result["tones"], title=f"Keyboard: {chord_result['symbol']}"),
        unsafe_allow_html=True,
    )
    chord_fretboard_labels = st.toggle("Show chord degrees on fretboard", key="chord_fretboard_degrees")
    components.html(
        render_fretboard_html(
            chord_result["tones"],
            root_note=chord_root,
            title=f"Guitar Fretboard: {chord_result['symbol']}",
            note_labels=chord_result["degrees"] if chord_fretboard_labels else chord_result["tones"],
        ),
        height=430,
        scrolling=True,
    )


def progression_playback_example(chords, analysis, description="", play_label="Play"):
    return {
        "key": analysis["key"],
        "chords": [chord.symbol for chord in chords],
        "numerals": [row["Roman numeral"] for row in analysis["rows"]],
        "voicings": [chord.voicing for chord in chords],
        "description": description,
        "play_label": play_label,
    }


def render_songwriting_tools(chords, analysis, manual_keys, instrument):
    key = Key(*analysis["key"].split())
    with st.expander("Songwriting tools"):
        tool = st.selectbox(
            "Choose a tool",
            ["Ask for a different ending", "Smooth out the bass", "Find a melody starting point"],
            index=None,
            placeholder="Choose a songwriting tool",
        )
        if tool is None:
            return

        if tool == "Ask for a different ending":
            goal = st.selectbox("Ending goal", ENDING_GOALS)
            ending_key = key
            if goal == "Lead into the chorus":
                chorus_keys = {key.name: key, **manual_keys}
                chorus_key = st.selectbox("Chorus key", list(chorus_keys))
                ending_key = chorus_keys[chorus_key]
            st.caption("The suggestions keep the opening and replace up to two chords at the end.")
            examples = [
                progression_playback_example(
                    suggestion, analyze_progression(suggestion, key), cue, "Play ending"
                )
                for suggestion, cue in build_endings(chords, ending_key, goal)
            ]
        elif tool == "Smooth out the bass":
            arranged, bass_line = smooth_bass_line(chords)
            st.dataframe(
                [
                    {"Original chord": original.symbol, "Suggested chord": suggested.symbol, "Bass note": bass}
                    for original, suggested, bass in zip(chords, arranged, bass_line)
                ],
                width="stretch",
                hide_index=True,
            )
            st.caption("The suggestion keeps your chord tones and any bass notes you specified with a slash.")
            examples = [
                progression_playback_example(
                    arranged, analyze_progression(arranged, key), "Bass line · " + " – ".join(bass_line), "Play bass line"
                )
            ]
        else:
            melody_rows, voicings = build_melody_start(chords)
            st.dataframe(melody_rows, width="stretch", hide_index=True)
            st.caption("Try singing the suggested notes, or swap one for another chord tone.")
            example = progression_playback_example(chords, analysis, play_label="Play melody")
            example["voicings"] = voicings
            examples = [example]

        components.html(
            render_progression_player_html(examples, instrument),
            height=130 * len(examples) + 20,
            scrolling=True,
        )


def render_progression_analysis():
    text = st.text_area(
        "Chord progression",
        value=DEFAULT_ANALYSIS_PROGRESSION,
        key="analysis_chord_progression",
        help="Separate chords with spaces, dashes, commas, or bar lines. Use chord symbols like Am, D7, Fmaj7, or C/E.",
        height=85,
        max_chars=512,
    )
    key_col, instrument_col, _ = st.columns([1, 1, 2])
    manual_keys = {f"{root} {mode}": Key(root, mode) for root in ROOT_OPTIONS for mode in ("major", "minor")}
    with key_col:
        key_choice = st.selectbox("Analysis key", ["Auto", *manual_keys])
    with instrument_col:
        instrument = st.selectbox("Playback instrument", ["Piano", "Acoustic guitar"], key="analysis_instrument")
    if not text.strip():
        st.info("Enter a chord progression to see its analysis.")
        return
    try:
        chords = parse_progression(text)
    except ValueError as error:
        st.warning(str(error))
        return

    if key_choice == "Auto":
        suggestions = {result["key"]: result for result in suggest_progression_keys(chords)}
        if len(suggestions) > 1:
            reading = st.selectbox("Suggested key", list(suggestions))
            diatonic_roles = {"Tonic", "Dominant", "Predominant", "Diatonic"}
            all_fit = all(row["Role"] in diatonic_roles for result in suggestions.values() for row in result["rows"])
            if all_fit:
                st.caption("All the chords fit each suggested key. Listen for which tonic feels like home.")
            else:
                st.caption("Several keys fit these chords closely. Listen for which tonic feels like home.")
        else:
            reading = next(iter(suggestions))
            st.markdown(f"**Suggested key · {reading}**")
        analysis = suggestions[reading]
    else:
        analysis = analyze_progression(chords, manual_keys[key_choice])

    st.dataframe(analysis["rows"], width="stretch", hide_index=True)
    playback_instrument = "piano" if instrument == "Piano" else "guitar"
    components.html(
        render_progression_player_html([progression_playback_example(chords, analysis)], playback_instrument),
        height=145,
        scrolling=True,
    )
    render_borrowing_handoff(chords, analysis)
    render_songwriting_tools(chords, analysis, manual_keys, playback_instrument)


def send_borrowed_chord(key, chord, source):
    st.session_state.borrowed_request = (key, chord, source)
    st.session_state.borrowed_revision = st.session_state.get("borrowed_revision", 0) + 1
    st.toast("Ready in Chord Colors → Borrow from a Mode.")


def render_borrowing_handoff(chords, analysis):
    key = Key(*analysis["key"].split())
    catalog, _ = build_borrowing_catalog(key.root, key.mode)
    options = {}
    for index, (chord, row) in enumerate(zip(chords, analysis["rows"]), start=1):
        if row["Role"] in ("Borrowed chord", "Chromatic", "Harmonic minor"):
            sources = matching_borrowed_sources(chord, catalog)
            if sources:
                options[f"{index} · {chord.symbol}"] = (chord, sources)
    if options:
        with st.expander("Explore borrowed chords"):
            position = st.selectbox("Chord from your progression", list(options))
            chord, sources = options[position]
            st.caption("Possible sources · " + ", ".join(f"{key.root} {source}" for source in sources))
            st.button("Send to Chord Colors", on_click=send_borrowed_chord, args=(key, chord, next(iter(sources))))
            request = st.session_state.get("borrowed_request")
            if request and request[:2] == (key, chord):
                st.caption("Open Chord Colors → Borrow from a Mode to hear this chord in context.")


def render_mood_progressions(root, progressions, chords):
    mood_col, instrument_col, _ = st.columns([1, 1, 2])
    with mood_col:
        mood = st.selectbox("Mood", PROGRESSION_MOODS, key="progression_mood")
    with instrument_col:
        instrument = st.selectbox(
            "Playback instrument", ["Piano", "Acoustic guitar"], key="progression_instrument"
        )
    st.caption(f"Examples use {root} as the root. Each progression shows its own key.")
    if mood == "Epic":
        st.caption("Playback spreads the chord tones across a wider range.")
    mood_examples = build_mood_progression_examples(root, mood)
    components.html(
        render_progression_player_html(mood_examples, "piano" if instrument == "Piano" else "guitar"),
        height=108 * len(mood_examples) + 20,
        scrolling=True,
    )

    st.subheader("Common Progressions")
    st.dataframe(
        build_progression_rows(progressions, chords, root),
        width="stretch",
        hide_index=True,
    )


def render_chord_colors(root, mode, romans, scale, chord_pattern):
    choices = chord_color_choices(romans, scale, chord_pattern)
    chord_col, color_col, melody_col, instrument_col = st.columns(4)
    with chord_col:
        base = st.selectbox("Base chord", list(choices), key="color_base_chord")
    degree = choices[base]
    colors = {color["symbol"]: color for color in build_chord_colors(romans, scale, chord_pattern, degree)}
    with color_col:
        symbol = st.selectbox("Chord color", list(colors))
    with melody_col:
        melody_note = st.selectbox(
            "Melody note",
            ROOT_OPTIONS,
            index=None,
            placeholder="Optional",
            key="color_melody_note",
        )
    with instrument_col:
        instrument = st.selectbox("Playback instrument", ["Piano", "Acoustic guitar"], key="color_instrument")

    rows = [
        {
            "Color": name,
            "Added to base chord": ", ".join(color["added"]) or "—",
            "Notes outside the key": ", ".join(color["outside_key"]) or "—",
        }
        for name, color in colors.items()
    ]
    if melody_note:
        for row, color in zip(rows, colors.values()):
            row[f"Melody {melody_note}"] = describe_melody_note(melody_note, color)
        st.caption(f"Playback includes {melody_note} over the selected chord.")
    st.dataframe(rows, width="stretch", hide_index=True)

    example = build_color_example(scale, romans, chord_pattern, degree, colors[symbol], f"{root} {mode}", melody_note)
    components.html(
        render_progression_player_html([example], "piano" if instrument == "Piano" else "guitar"),
        height=175,
        scrolling=True,
    )

    with st.expander("Theory reference"):
        st.markdown("**Extended chords by scale degree**")
        st.dataframe(build_extended_chord_rows(romans, scale, chord_pattern), width="stretch", hide_index=True)
        st.markdown("**Altered dominant colors**")
        st.dataframe(build_altered_dominant_rows(root), width="stretch", hide_index=True)


def render_borrow_from_mode(root, mode):
    request = st.session_state.get("borrowed_request")
    revision = st.session_state.get("borrowed_revision", 0)
    key = Key(root, mode)
    if request:
        key, incoming, _ = request
        st.caption(f"From your progression · {incoming.symbol} in {key.name}")
        if st.button("Return to selected key"):
            st.session_state.pop("borrowed_request", None)
            st.rerun()

    catalog, modal_reference = build_borrowing_catalog(key.root, key.mode)
    source_options = {
        f"{key.root} {entry['Mode']}": entry["Mode"] for entry in modal_reference
        if any(entry["Mode"] in variants for variants in catalog.values())
    }
    preferred_source = request[2] if request else ("Aeolian" if key.mode == "major" else "Ionian")
    source_col, chord_col, melody_col, instrument_col = st.columns(4)
    st.caption(f"Home key · {key.name}")
    with source_col:
        source = source_options[st.selectbox(
            "Parallel source mode",
            list(source_options),
            index=list(source_options.values()).index(preferred_source),
            key=f"borrow_mode_{key.name}_{revision}",
        )]
    choices = {
        f"{variants[source]['numeral']} · {variants[source]['symbol']}": (variants[source], tuple(variants))
        for variants in catalog.values() if source in variants
    }
    default = 0
    if request:
        matches = matching_borrowed_sources(incoming, catalog)
        if source in matches:
            variant = matches[source]
            label = f"{variant['numeral']} · {incoming.symbol}"
            if incoming.symbol != variant["symbol"]:
                tones = [variant["spellings"][note % 12] for note in incoming.voicing[1:]]
                choices[label] = ({**variant, "symbol": incoming.symbol, "tones": tones}, tuple(matches))
            default = list(choices).index(label)
    elif key.mode == "major" and source == "Aeolian":
        default = next(index for index, (variant, _) in enumerate(choices.values()) if variant["numeral"] == "iv")
    with chord_col:
        choice = st.selectbox(
            "Borrowed chord", list(choices), index=default, key=f"borrow_chord_{key.name}_{revision}_{source}"
        )
    with melody_col:
        melody = st.selectbox("Melody note", ROOT_OPTIONS, index=None, placeholder="Optional", key="borrow_melody")
    with instrument_col:
        instrument = st.selectbox("Playback instrument", ["Piano", "Acoustic guitar"], key="borrow_instrument")

    rows = [
        {
            "Chord": variant["symbol"],
            "Roman numeral": variant["numeral"],
            "Chord tones": " – ".join(variant["tones"]),
            "Source modes": ", ".join(sources),
        }
        for variant, sources in choices.values()
    ]
    if melody:
        for row, (variant, _) in zip(rows, choices.values()):
            row[f"Melody {melody}"] = describe_melody_note(melody, variant)
        st.caption(f"Playback includes {melody} over the borrowed chord.")

    st.dataframe(rows, width="stretch", hide_index=True)
    example = build_borrowed_example(key, choices[choice][0], melody)
    components.html(
        render_progression_player_html([example], "piano" if instrument == "Piano" else "guitar"),
        height=175,
        scrolling=True,
    )
    with st.expander("Theory reference"):
        st.markdown("**Parallel modes**")
        st.dataframe(modal_reference, width="stretch", hide_index=True)
        st.markdown("**Borrowed chords and their source modes**")
        grouped = [
            {
                "Chord": next(iter(variants.values()))["symbol"],
                "Sources": ", ".join(f"{mode} ({variant['numeral']})" for mode, variant in variants.items()),
            }
            for variants in catalog.values()
        ]
        st.dataframe(grouped, width="stretch", hide_index=True)


def render_transition_workspace(root, mode, chords, romans):
    source = st.radio("Progression source", ["Selected key", "My progression"], horizontal=True)
    custom_chords = None
    if source == "My progression":
        original = st.session_state.get("analysis_chord_progression", DEFAULT_ANALYSIS_PROGRESSION)
        if st.button("Copy from analyzer"):
            st.session_state.transition_progression_draft = original
            st.session_state.transition_progression_editor = original
        st.session_state.setdefault(
            "transition_progression_editor", st.session_state.get("transition_progression_draft", original)
        )
        text = st.text_area(
            "Your progression",
            key="transition_progression_editor",
            height=85,
            max_chars=512,
            help="Separate chord symbols with spaces, dashes, commas, or bar lines.",
            on_change=lambda: st.session_state.update(
                transition_progression_draft=st.session_state.transition_progression_editor
            ),
        )
        try:
            custom_chords = parse_progression(text)
        except ValueError as error:
            st.warning(str(error))
            return
        destinations = {f"{index + 1} · {chord.symbol}": index for index, chord in enumerate(custom_chords) if index}
    else:
        destinations = {f"{romans[index]} · {chords[index]}": index for index in range(1, len(chords))}

    destination_col, approach_col, instrument_col = st.columns(3)
    with destination_col:
        destination = st.selectbox("Destination chord", list(destinations))
    index = destinations[destination]
    approaches = TRANSITION_APPROACHES
    if custom_chords and custom_chords[index].pitch == get_note_index(root):
        approaches = ("Direct", "Dominant", "Tritone substitute")
    with approach_col:
        approach = st.selectbox("Approach", approaches)
    with instrument_col:
        instrument = st.selectbox("Playback instrument", ["Piano", "Acoustic guitar"], key="transition_instrument")
    if custom_chords:
        example = build_custom_chord_transition(custom_chords, Key(root, mode), index, approach)
        st.caption(f"Chord {index + 1} is the destination. A dominant or tritone approach adds a chord immediately before it.")
    else:
        example = build_chord_transition(root, mode, chords, romans, index, approach)
    components.html(
        render_progression_player_html([example], "piano" if instrument == "Piano" else "guitar"),
        height=175,
        scrolling=True,
    )


def render_chord_transitions(root, mode, scale, chords, romans):
    render_transition_workspace(root, mode, chords, romans)
    with st.expander("Theory reference"):
        st.dataframe(build_secondary_dominant_rows(scale, root), width="stretch", hide_index=True)


def main():
    st.set_page_config(page_title="Music Key Finder", page_icon=":musical_score:", layout="wide")

    st.title("Music Key Finder")
    st.caption("Explore music theory tools and lyric prosody analysis for songwriting.")

    section = st.radio("Workspace", ["Music", "Lyrics"], horizontal=True, label_visibility="collapsed")
    if section == "Lyrics":
        render_lyrics_section()
        return

    input_col_1, input_col_2 = st.columns([1, 1])
    with input_col_1:
        root = st.selectbox("Root note", ROOT_OPTIONS, key="key_root", on_change=sync_scale_selection)
    with input_col_2:
        mode = st.selectbox("Mode", ["major", "minor"], key="key_mode", on_change=sync_scale_selection)

    pattern, chord_pattern, romans, progressions = get_mode_data(mode)
    scale = build_scale(root, pattern)
    chords = build_chords(scale, chord_pattern)
    relative_key = get_relative_key(scale, mode)

    show_key_summary(root, mode, scale, chords, relative_key)

    scales_tab, chord_finder_tab, progressions_tab, colors_tab, transitions_tab = st.tabs(
        [
            "Scales",
            "Chord Finder",
            "Progressions",
            "Chord Colors",
            "Chord Transitions",
        ]
    )

    with scales_tab:
        st.subheader("Scales")

        scale_col_1, scale_col_2 = st.columns(2)
        with scale_col_1:
            scale_root = st.selectbox("Root", ROOT_OPTIONS, key="scale_root")
        with scale_col_2:
            scale_mode = st.selectbox("Mode", get_scale_mode_names(), key="scale_mode")

        scale_result = build_scale_finder_result(scale_root, scale_mode)
        playback_col, instrument_col, _ = st.columns([2, 3, 7], vertical_alignment="center")
        with instrument_col:
            scale_instrument = st.selectbox(
                "Playback instrument", ["Piano", "Acoustic guitar"], label_visibility="collapsed"
            )
        with playback_col:
            components.html(
                render_scale_player_html(scale_result["notes"], "piano" if scale_instrument == "Piano" else "guitar"),
                height=52,
            )
        scale_chord_rows = build_scale_chord_rows(scale_result["rows"])
        st.subheader(scale_result["name"])
        st.dataframe(
            scale_chord_rows,
            width="stretch",
            hide_index=True,
        )
        if any(row["Chord"] == "—" for row in scale_chord_rows):
            st.caption("A dash marks a scale tone without a complete triad in this scale.")
        st.markdown(
            render_keyboard_html(scale_result["notes"], title=f"Keyboard: {scale_result['name']}"),
            unsafe_allow_html=True,
        )
        scale_fretboard_labels = st.toggle("Show scale degrees on fretboard", key="scale_fretboard_degrees")
        positions = build_fretboard_positions(scale_mode, scale_result)
        title_col, position_col = st.columns([3, 2], vertical_alignment="center")
        title_col.markdown(f"**Guitar Fretboard: {scale_result['name']}**")
        selected_positions = position_col.multiselect(
            "Fretboard positions",
            list(positions),
            max_selections=len(POSITION_COLORS),
            placeholder="Select up to 3 positions",
            label_visibility="collapsed",
            key=f"scale_fretboard_positions_{scale_root}_{scale_mode}",
        )
        fretboard_scale = positions[selected_positions[0]][1] if len(selected_positions) == 1 else scale_result
        fretboard_roots = [positions[label][0] for label in selected_positions] or [scale_root]
        if scale_fretboard_labels and len(set(fretboard_roots)) > 1:
            st.caption(f"Fretboard degrees are relative to {scale_result['name']}.")
        components.html(
            render_fretboard_html(
                fretboard_scale["notes"],
                title=None,
                note_labels=fretboard_scale["degrees"] if scale_fretboard_labels else fretboard_scale["notes"],
                positions=[(label, positions[label][2]) for label in selected_positions],
                root_notes=fretboard_roots,
            ),
            height=430,
            scrolling=True,
        )

    with chord_finder_tab:
        st.subheader("Chord Finder")
        build_tab, identify_tab = st.tabs(["Build a Chord", "Identify by Notes"])
        with build_tab:
            render_chord_builder(root)
        with identify_tab:
            components.html(render_chord_picker_html(), height=740, scrolling=True)

    with progressions_tab:
        mood_tab, analysis_tab = st.tabs(["Explore by Mood", "Analyze My Progression"])
        with mood_tab:
            render_mood_progressions(root, progressions, chords)
        with analysis_tab:
            render_progression_analysis()

    with colors_tab:
        extensions_tab, borrow_tab = st.tabs(
            ["Extensions & Alterations", "Borrow from a Mode"],
            default="Borrow from a Mode" if st.session_state.get("borrowed_request") else None,
        )
        with extensions_tab:
            render_chord_colors(root, mode, romans, scale, chord_pattern)
        with borrow_tab:
            render_borrow_from_mode(root, mode)

    with transitions_tab:
        render_chord_transitions(root, mode, scale, chords, romans)

if __name__ == "__main__":
    main()
