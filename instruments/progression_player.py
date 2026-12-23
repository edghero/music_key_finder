import json
from html import escape
from pathlib import Path
from string import Template


def render_progression_player_html(examples, instrument):
    rows = []
    for index, example in enumerate(examples):
        key = escape(example["key"])
        chords = escape(" – ".join(example["chords"]))
        numerals = escape(" – ".join(example["numerals"]))
        description = escape(example["description"])
        play_label = escape(example.get("play_label", "Play"))
        rows.append(f"""
        <article>
            <div>
                <h2>{chords}</h2>
                <p class="formula">{numerals} <span>· {key}</span></p>
            </div>
            <button type="button" data-example="{index}" data-label="{play_label}"
                aria-label="{play_label} {chords}">{play_label}</button>
            <p class="description">{description}</p>
        </article>
        """)

    audio_script = Path(__file__).with_name("note_playback.js").read_text(encoding="utf-8")
    template = Template("""
    <!doctype html>
    <html lang="en">
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Progression examples</title>
    <style>
        :root { color-scheme: light dark; color: CanvasText; }
        body { margin: 0; font: 1rem/1.4 system-ui, sans-serif; }
        main { display: grid; gap: 0.65rem; }
        article {
            display: grid;
            grid-template-columns: minmax(0, 1fr) auto;
            gap: 0.25rem 0.75rem;
            align-items: start;
            padding: 0.65rem 0.85rem;
            border: 1px solid color-mix(in srgb, CanvasText 24%, Canvas);
            border-radius: 0.6rem;
        }
        h2 { font-size: 1rem; margin: 0; }
        p { margin: 0; }
        .formula, .description, #progression-status { font-size: 0.85rem; }
        .formula { margin-top: 0.15rem; }
        .formula span { white-space: nowrap; }
        .description { grid-column: 1 / -1; }
        .description:empty { display: none; }
        button {
            min-width: 5.5rem;
            background: Canvas;
            border: 1px solid GrayText;
            border-radius: 0.5rem;
            color: CanvasText;
            cursor: pointer;
            font: inherit;
            padding: 0.3rem 0.65rem;
        }
        button:disabled { cursor: default; opacity: 0.55; }
    </style>
    <main>
        $rows
        <p id="progression-status" role="status"></p>
    </main>
    <script>
        $audio_script

        const examples = $voicings;
        const instrument = $instrument;
        const buttons = document.querySelectorAll("button[data-example]");
        const playbackStatus = document.getElementById("progression-status");
        for (const button of buttons) {
            button.addEventListener("click", async () => {
                for (const control of buttons) control.disabled = true;
                button.textContent = "Playing…";
                const voicing = examples[Number(button.dataset.example)];
                const duration = await playNoteGroups(voicing, 0.88, playbackStatus, 1.0, instrument);
                if (duration > 0) {
                    await new Promise(resolve => setTimeout(resolve, duration * 1000));
                }
                button.textContent = button.dataset.label;
                for (const control of buttons) control.disabled = false;
            });
        }
    </script>
    </html>
    """)
    return template.substitute(
        rows="".join(rows),
        audio_script=audio_script,
        voicings=json.dumps([example["voicings"] for example in examples]),
        instrument=json.dumps(instrument),
    )
