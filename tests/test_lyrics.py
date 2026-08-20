import unittest

from lyrics import analyze_line, analyze_lyrics, analyze_word, lyrics_to_dataframe
from lyrics.spanish import find_sinalefa_candidates, syllabify_spanish


class LyricAnalyzerTests(unittest.TestCase):
    def test_spanish_common_words(self):
        cases = {
            "casa": ["ca", "sa"],
            "canción": ["can", "ción"],
            "tierra": ["tie", "rra"],
            "poeta": ["po", "e", "ta"],
            "país": ["pa", "ís"],
            "quiero": ["quie", "ro"],
            "vergüenza": ["ver", "güen", "za"],
        }
        for word, expected in cases.items():
            with self.subTest(word=word):
                self.assertEqual(syllabify_spanish(word), expected)

    def test_spanish_line_and_stress(self):
        result = analyze_line("Dando vueltas en la cama", language="es")
        self.assertEqual(result["language"], "es")
        self.assertEqual(result["word_count"], 5)
        self.assertEqual(result["linguistic_syllable_count"], 8)
        self.assertEqual(result["words"][0]["stress_index"], 0)

    def test_spanish_punctuation_and_sinalefa(self):
        result = analyze_line("¿Dónde estás, amor...?", language="es")
        self.assertEqual(result["word_count"], 3)
        self.assertEqual(result["linguistic_syllable_count"], 6)
        self.assertEqual(find_sinalefa_candidates(["de", "ayer"]), [{"left_word": "de", "right_word": "ayer"}])

    def test_english_simple_and_fallback_words(self):
        music = analyze_word("music", language="en")
        beautiful = analyze_word("beautiful", language="en")
        madeup = analyze_word("ohhhh", language="en")
        self.assertGreaterEqual(music["syllable_count"], 1)
        self.assertGreaterEqual(beautiful["syllable_count"], 2)
        self.assertIn(madeup["confidence"], {"low", "high"})

    def test_english_contractions_and_punctuation(self):
        result = analyze_line("love, don't leave tonight", language="en")
        self.assertEqual(result["word_count"], 4)
        self.assertGreaterEqual(result["linguistic_syllable_count"], 4)

    def test_multiline_and_dataframe(self):
        results = analyze_lyrics({"Verse 1": ["Dando vueltas en la cama", "de ayer"]}, language="es")
        self.assertEqual(results[0]["section"], "Verse 1")
        self.assertEqual(results[1]["estimated_poetic_syllable_count"], results[1]["linguistic_syllable_count"] - 1)
        df = lyrics_to_dataframe(results)
        self.assertEqual(list(df["section"])[0], "Verse 1")
        self.assertIn("density_flag", df.columns)


if __name__ == "__main__":
    unittest.main()
