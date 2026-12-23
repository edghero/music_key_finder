import json
from pathlib import Path
from string import Template

from instruments.guitar import render_fretboard_html
from instruments.piano import render_keyboard_html
from theory.chord_identification import NOTE_NAMES, build_chord_identification_index


def render_chord_picker_html():
    template_path = Path(__file__).with_name("chord_picker.html")
    template = Template(template_path.read_text(encoding="utf-8"))
    return template.substitute(
        keyboard=render_keyboard_html([], octaves=2, selectable=True),
        fretboard=render_fretboard_html([], selectable=True),
        note_names=json.dumps(NOTE_NAMES),
        chord_index=json.dumps(build_chord_identification_index()),
        audio_script=template_path.with_name("note_playback.js").read_text(encoding="utf-8"),
    )
