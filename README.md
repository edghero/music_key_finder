# Songwriter's Best Friend

A Streamlit music theory helper for exploring keys, scales, diatonic chords, progressions, tonicization, tritone substitutions, modal interchange, borrowed chords, and extended or altered chord colors.

## Run The Streamlit App

```zsh
source venv/bin/activate
streamlit run app.py
```

## Project Structure

```text
music_key_finder/
├── app.py
├── main.py
├── theory/
├── instruments/
├── data/
└── README.md
```

- `app.py`: Streamlit UI layer.
- `main.py`: Optional terminal interface.
- `theory/`: Core music logic.
- `instruments/`: Future piano and guitar visualizations.
- `data/`: Future saved scales, progressions, or exports.

## Lyric Analyzer

The app includes a Lyrics workspace for bilingual English/Spanish syllable and prosody analysis. It preserves line text, splits words into syllables, reports line-level syllable density, identifies stress where practical, and marks Spanish sinalefa candidates as optional poetic reductions.

English analysis uses the optional `pronouncing` package/CMU Pronouncing Dictionary when installed, then falls back to transparent heuristics for unknown words. Spanish analysis uses local orthographic syllabification and stress rules.

Run tests with:

```zsh
python -m unittest discover tests
```

Core API:

```python
from lyrics import analyze_lyrics, lyrics_to_dataframe

results = analyze_lyrics("Dando vueltas en la cama", language="es")
df = lyrics_to_dataframe(results)
```

Future extension points live in `lyrics/analyzer.py` and `lyrics/visualization.py` for section diagnostics, matplotlib charts, and eventual melody/MIDI alignment.
