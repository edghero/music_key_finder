import json
from html import escape
from pathlib import Path
from string import Template


def render_lyric_rehearsal(rows, cues, instrument, seconds_per_slot, voice_start=None, pitches=()):
    labels = {(cue["slot"], cue["position"]): cue["label"] for cue in pitches}
    slots = "".join(
        f'<div class="slot"><span>{escape(str(row["Bar"]))}.{escape(row["Beat"])}</span>'
        f'<strong>{escape(row["Chord"] or "—")}</strong>'
        + " ".join(
            f'<span class="unit">{escape(unit)}'
            + (f' <small>{escape(labels[(row["Slot"], index)])}</small>' if (row["Slot"], index) in labels else "")
            + '</span>'
            for index, unit in enumerate(row["Syllables"].split(" / ")) if unit
        )
        + '</div>'
        for row in rows
    )
    template = Template("""
    <!doctype html>
    <html lang="en">
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Lyric rehearsal</title>
    <style>
        :root { color-scheme: light dark; color: CanvasText; }
        body { margin: 0; font: 1rem/1.45 system-ui, sans-serif; }
        .transport { display: flex; align-items: center; flex-wrap: wrap; gap: .5rem; margin-bottom: .6rem; }
        button {
            background: Canvas; border: 1px solid GrayText; border-radius: .5rem;
            color: CanvasText; cursor: pointer; font: inherit; padding: .3rem .65rem;
        }
        button:disabled { opacity: .55; cursor: default; }
        .voice-track {
            display: flex; align-items: center; flex-wrap: wrap; gap: .5rem; margin-bottom: .6rem;
        }
        details { margin-bottom: .6rem; }
        summary { cursor: pointer; margin-bottom: .35rem; }
        [hidden] { display: none !important; }
        .beat-strip { display: flex; gap: .35rem; padding: .25rem; overflow-x: auto; }
        .slot {
            display: grid; min-width: 3.2rem; align-content: start; text-align: center;
            border: 1px solid GrayText; border-radius: .4rem; padding: .2rem .35rem;
            font-size: .85rem; white-space: nowrap;
        }
        .slot.active { outline: 2px solid #5688f4; outline-offset: -1px; }
        .unit.playing { background: #5688f444; border-radius: .2rem; }
    </style>
    <div class="transport">
        <button id="play-pitches" type="button">Play syllable notes</button>
        <button id="play-pitches-together" type="button">Play syllable notes with chords</button>
        <button id="play" type="button">Play chords</button>
        <button id="stop" type="button" disabled>Stop</button>
        <span id="status" role="status"></span>
    </div>
    <div class="beat-strip">$slots</div>
    <details id="voice-track" hidden>
        <summary>Play a recording</summary>
        <div class="voice-track">
            <label for="voice">Spoken take</label>
            <input id="voice" type="file" accept="audio/*,.wav,.mp3,.m4a,.ogg,.webm">
            <button id="play-voice" type="button" disabled>Play recording</button>
            <button id="play-together" type="button" disabled>Play recording with chords</button>
        </div>
    </details>
    <script>
        $audio_script
        const cues = $cues;
        const instrument = $instrument;
        const secondsPerSlot = $seconds_per_slot;
        const voiceStart = $voice_start;
        const pitches = $pitches;
        const cells = document.querySelectorAll(".slot");
        const syllablesBySlot = Array.from(cells, cell => cell.querySelectorAll(".unit"));
        const play = document.getElementById("play");
        const voiceInput = document.getElementById("voice");
        const playVoice = document.getElementById("play-voice");
        const playTogether = document.getElementById("play-together");
        const playPitches = document.getElementById("play-pitches");
        const playPitchesTogether = document.getElementById("play-pitches-together");
        const stop = document.getElementById("stop");
        const playbackStatus = document.getElementById("status");
        let run;
        let activeCell;
        let activeUnit;
        let decodedFile;
        let decodedVoice;
        playPitches.hidden = pitches.length === 0;
        playPitchesTogether.hidden = pitches.length === 0 || cues.length === 0;
        if (voiceStart === null) {
            document.getElementById("voice-track").remove();
            playVoice.hidden = true;
            playTogether.hidden = true;
        } else {
            document.getElementById("voice-track").hidden = false;
        }
        play.hidden = cues.length === 0;
        playTogether.hidden = voiceStart === null || cues.length === 0;

        function updateControls() {
            const file = voiceInput.files[0];
            play.disabled = !!run;
            playVoice.disabled = !!run || !file;
            playTogether.disabled = !!run || !file;
            voiceInput.disabled = !!run;
            playPitches.disabled = !!run;
            playPitchesTogether.disabled = !!run;
            stop.disabled = !run;
        }

        function stopPlayback() {
            run?.abort();
            run = null;
            activeCell?.classList.remove("active");
            activeCell = null;
            activeUnit?.classList.remove("playing");
            activeUnit = null;
            updateControls();
        }

        async function startPlayback(withChords, withVoice, withPitches = false) {
            playbackStatus.textContent = "";
            run = new AbortController();
            const playback = run;
            updateControls();
            let buffer;
            if (withVoice) {
                const ready = await playTimedGroups([], playbackStatus, instrument, playback.signal);
                if (run !== playback) return;
                if (!ready) {
                    stopPlayback();
                    return;
                }
                try {
                    const file = voiceInput.files[0];
                    if (file !== decodedFile) {
                        const decoded = await audioContext.decodeAudioData(await file.arrayBuffer());
                        if (run !== playback) return;
                        decodedFile = file;
                        decodedVoice = decoded;
                    }
                    buffer = decodedVoice;
                } catch {
                    if (run !== playback) return;
                    playbackStatus.textContent = "This recording could not be read. Try a WAV or MP3 file.";
                    stopPlayback();
                    return;
                }
            }
            const groups = withChords ? [...cues] : [];
            if (withPitches) groups.push(...pitches.filter(cue => cue.notes.length));
            const timing = await playTimedGroups(groups, playbackStatus, instrument, playback.signal);
            if (run !== playback) return;
            if (!timing) {
                stopPlayback();
                return;
            }
            const start = timing.startTime;
            const strip = cells[0].parentElement;
            strip.scrollLeft = 0;
            let end = cells.length * secondsPerSlot;
            if (buffer) {
                const voice = audioContext.createBufferSource();
                voice.buffer = buffer;
                voice.connect(audioOutput);
                const cancelVoice = () => voice.stop();
                voice.onended = () => {
                    playback.signal.removeEventListener("abort", cancelVoice);
                    voice.disconnect();
                };
                playback.signal.addEventListener("abort", cancelVoice, { once: true });
                voice.start(start + voiceStart);
                end = Math.max(end, voiceStart + buffer.duration);
            }
            let pitchIndex = 0;
            function showBeat() {
                if (run !== playback) return;
                const elapsed = audioContext.currentTime - start;
                if (elapsed >= end) {
                    stopPlayback();
                    return;
                }
                const next = cells[Math.floor(elapsed / secondsPerSlot)];
                if (next !== activeCell) {
                    activeCell?.classList.remove("active");
                    next?.classList.add("active");
                    if (next && next.offsetLeft + next.offsetWidth > strip.scrollLeft + strip.clientWidth) {
                        strip.scrollLeft = next.offsetLeft - strip.offsetLeft;
                    }
                    activeCell = next;
                }
                if (withPitches) {
                    while (pitchIndex < pitches.length && pitches[pitchIndex].offset <= elapsed) pitchIndex++;
                    const cue = pitches[pitchIndex - 1];
                    const unit = cue && elapsed < cue.offset + cue.duration
                        ? syllablesBySlot[cue.slot - 1][cue.position] : null;
                    if (unit !== activeUnit) {
                        activeUnit?.classList.remove("playing");
                        unit?.classList.add("playing");
                        activeUnit = unit;
                    }
                }
                requestAnimationFrame(showBeat);
            }
            showBeat();
        }
        voiceInput.addEventListener("change", () => {
            decodedFile = undefined;
            decodedVoice = undefined;
            playbackStatus.textContent = "";
            updateControls();
        });
        play.addEventListener("click", () => startPlayback(true, false));
        playVoice.addEventListener("click", () => startPlayback(false, true));
        playTogether.addEventListener("click", () => startPlayback(true, true));
        playPitches.addEventListener("click", () => startPlayback(false, false, true));
        playPitchesTogether.addEventListener("click", () => startPlayback(true, false, true));
        stop.addEventListener("click", stopPlayback);
        window.addEventListener("pagehide", stopPlayback);
    </script>
    </html>
    """)
    return template.substitute(
        slots=slots,
        cues=json.dumps(cues),
        instrument=json.dumps(instrument),
        seconds_per_slot=json.dumps(seconds_per_slot),
        voice_start=json.dumps(voice_start),
        pitches=json.dumps(pitches),
        audio_script=Path(__file__).with_name("note_playback.js").read_text(encoding="utf-8"),
    )
