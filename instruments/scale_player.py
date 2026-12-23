import json
from pathlib import Path
from string import Template

from theory.scales import get_note_index


def render_scale_player_html(notes, instrument="piano"):
    root = get_note_index(notes[0])
    # Start in octave four and keep ascending when the scale crosses C.
    midi_notes = [60 + root + (get_note_index(note) - root) % 12 for note in notes]
    midi_notes.append(60 + root + 12)
    audio_script = Path(__file__).with_name("note_playback.js").read_text(encoding="utf-8")
    template = Template("""
    <!doctype html>
    <html lang="en">
    <meta charset="utf-8">
    <title>Scale playback</title>
    <style>
        :root { color-scheme: light dark; }
        body { margin: 0; font: 1rem/1.4 system-ui, sans-serif; }
        button {
            background: Canvas;
            border: 1px solid GrayText;
            border-radius: 0.5rem;
            color: CanvasText;
            cursor: pointer;
            font: inherit;
            padding: 0.35rem 0.75rem;
        }
        button:disabled { cursor: default; opacity: 0.55; }
        #scale-playback-status { color: CanvasText; font-size: 0.85rem; margin-left: 0.5rem; }
    </style>
    <button id="play-scale" type="button">Play scale</button>
    <span id="scale-playback-status" role="status"></span>
    <script>
        $audio_script

        const scaleNotes = $midi_notes;
        const instrument = $instrument;
        const button = document.getElementById("play-scale");
        const playbackStatus = document.getElementById("scale-playback-status");
        button.addEventListener("click", async () => {
            button.disabled = true;
            const duration = await playNotes(scaleNotes, 0.4, playbackStatus, 0.32, instrument);
            if (duration > 0) {
                playbackStatus.textContent = "Playing…";
                await new Promise(resolve => setTimeout(resolve, duration * 1000));
                playbackStatus.textContent = "";
            }
            button.disabled = false;
        });
    </script>
    </html>
    """)
    return template.substitute(
        audio_script=audio_script, midi_notes=json.dumps(midi_notes), instrument=json.dumps(instrument)
    )
