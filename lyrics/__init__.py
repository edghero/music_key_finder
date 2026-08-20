"""Lyric syllable and prosody analysis tools."""

from lyrics.analyzer import analyze_line, analyze_lyrics, analyze_word, detect_language
from lyrics.dataframe import lyrics_to_dataframe

__all__ = [
    "analyze_line",
    "analyze_lyrics",
    "analyze_word",
    "detect_language",
    "lyrics_to_dataframe",
]
