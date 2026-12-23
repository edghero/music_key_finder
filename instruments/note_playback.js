let audioContext;
let audioOutput;

const INSTRUMENT_VOICES = {
    synth: { waveform: "triangle", attack: 0.012, partials: [[1, 1, 0]] },
    piano: {
        waveform: "sine",
        attack: 0.004,
        // A struck string has slightly sharp upper partials that fade quickly.
        partials: [
            [1, 0.52, 0.60], [2.002, 0.26, 0.28], [3.009, 0.12, 0.16],
            [4.022, 0.08, 0.09], [5.045, 0.05, 0.055], [6.082, 0.03, 0.035],
        ],
    },
    guitar: {
        waveform: "sine",
        attack: 0.002,
        // Emphasize the lower harmonics and let the bright pluck decay first.
        partials: [
            [1, 0.46, 0.37], [2, 0.27, 0.22], [3, 0.18, 0.13], [4, 0.10, 0.08],
            [5, 0.025, 0.05], [6, 0.04, 0.035], [7, 0.035, 0.025],
        ],
    },
};

function playNotes(midiNotes, duration, status, spacing = 0, instrument = "synth") {
    const groups = spacing > 0 ? midiNotes.map(note => [note]) : [midiNotes];
    return playNoteGroups(groups, duration, status, spacing, instrument);
}

async function playNoteGroups(groups, duration, status, spacing, instrument) {
    try {
        if (!audioContext) {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            if (!AudioContext) {
                status.textContent = "Audio playback is unavailable in this browser.";
                return 0;
            }
            audioContext = new AudioContext();
            audioOutput = audioContext.createDynamicsCompressor();
            audioOutput.connect(audioContext.destination);
        }
        if (audioContext.state !== "running") {
            await audioContext.resume();
        }
        status.textContent = "";

        const startTime = audioContext.currentTime;
        const voice = INSTRUMENT_VOICES[instrument];
        for (const [index, notes] of groups.entries()) {
            const start = startTime + index * spacing;
            const volume = 0.22 / Math.sqrt(notes.length);
            for (const midiNote of notes) {
                const frequency = 440 * 2 ** ((midiNote - 69) / 12);
                scheduleNote(voice, frequency, volume, start, duration);
            }
        }
        return (groups.length - 1) * spacing + duration;
    } catch {
        status.textContent = "Audio couldn't play. Try again.";
        return 0;
    }
}

function scheduleNote(voice, frequency, volume, start, duration) {
    for (const [ratio, strength, decay] of voice.partials) {
        const oscillator = audioContext.createOscillator();
        oscillator.type = voice.waveform;
        oscillator.frequency.value = frequency * ratio;

        const envelope = audioContext.createGain();
        const attackEnd = start + voice.attack;
        const peak = volume * strength;
        envelope.gain.setValueAtTime(0, start);
        envelope.gain.linearRampToValueAtTime(peak, attackEnd);
        if (decay) {
            const releaseTime = start + duration - 0.06;
            const releaseLevel = Math.max(0.000001, peak * Math.exp(-(releaseTime - attackEnd) / decay));
            envelope.gain.exponentialRampToValueAtTime(releaseLevel, releaseTime);
        }
        envelope.gain.exponentialRampToValueAtTime(decay ? 0.000001 : 0.001, start + duration);
        oscillator.connect(envelope);
        envelope.connect(audioOutput);
        oscillator.onended = () => {
            oscillator.disconnect();
            envelope.disconnect();
        };
        oscillator.start(start);
        oscillator.stop(start + duration);
    }
}
