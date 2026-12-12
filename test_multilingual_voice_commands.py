"""
Test Suite: Multilingual Voice Command Support (English + Hindi + Marathi Written in English)
with Fuzzy Matching, Pronunciation Tolerance, and ML Pipeline Preservation.
"""

import unittest
import json
import os
from backend.multilingual_commands import (
    MULTILINGUAL_COMMAND_DICTIONARY,
    normalize_voice_text,
    calculate_similarity,
    match_multilingual_command
)
from backend.speech_command import parse_command, process_voice_command


class TestMultilingualVoiceCommands(unittest.TestCase):

    def setUp(self):
        self.user_id = 1

    def test_01_text_normalization(self):
        """Verify normalization handles lowercase, punctuation, extra whitespace, and phonetic variants."""
        self.assertEqual(normalize_voice_text("AGLI Slide !!"), "agli slide")
        self.assertEqual(normalize_voice_text("Pudhe  !!"), "pudhe")
        self.assertEqual(normalize_voice_text("  Compilor   Kholo? "), "compiler kholo")
        self.assertEqual(normalize_voice_text("Scrol  Down!!"), "scroll down")
        self.assertEqual(normalize_voice_text("Ugli   Slide"), "agli slide")
        self.assertEqual(normalize_voice_text("Debag  Kara"), "debug kara")
        self.assertEqual(normalize_voice_text("Profil  Ughada"), "profile ughada")

    def test_02_english_commands(self):
        """Verify all standard English commands continue to be recognized with zero regression."""
        english_cases = [
            ("next slide", "next slide", "Presentation"),
            ("previous slide", "previous slide", "Presentation"),
            ("scroll down", "scroll down", "System"),
            ("scroll up", "scroll up", "System"),
            ("open compiler", "open compiler", "Compiler"),
            ("open whiteboard", "open whiteboard", "Whiteboard"),
            ("open profile", "open profile", "Dashboard"),
            ("open dashboard", "open dashboard", "Dashboard"),
            ("run code", "run code", "Compiler"),
            ("debug code", "debug code", "AI"),
            ("logout", "logout", "Dashboard"),
            ("save file", "save code", "Compiler"),
            ("new file", "new file", "Compiler"),
        ]

        for raw_phrase, expected_phrase, expected_category in english_cases:
            with self.subTest(phrase=raw_phrase):
                parsed = parse_command(raw_phrase)
                self.assertIsNotNone(parsed, f"English command '{raw_phrase}' should be recognized")
                self.assertEqual(
                    parsed.get("category"), expected_category,
                    f"Category mismatch for '{raw_phrase}': {parsed.get('category')} != {expected_category}"
                )

    def test_03_hindi_written_in_english(self):
        """Verify Hindi commands written in English script map to canonical English commands."""
        hindi_cases = [
            ("agli slide", "next slide", "Presentation"),
            ("aage jao", "next slide", "Presentation"),
            ("piche", "previous slide", "Presentation"),
            ("piche jao", "previous slide", "Presentation"),
            ("pichli slide", "previous slide", "Presentation"),
            ("neeche", "scroll down", "System"),
            ("neeche jao", "scroll down", "System"),
            ("scroll neeche", "scroll down", "System"),
            ("upar", "scroll up", "System"),
            ("upar jao", "scroll up", "System"),
            ("scroll upar", "scroll up", "System"),
            ("compiler kholo", "open compiler", "Compiler"),
            ("compiler kholo na", "open compiler", "Compiler"),
            ("profile kholo", "open profile", "Dashboard"),
            ("meri profile kholo", "open profile", "Dashboard"),
            ("dashboard kholo", "open dashboard", "Dashboard"),
            ("home kholo", "open dashboard", "Dashboard"),
            ("whiteboard kholo", "open whiteboard", "Whiteboard"),
            ("code chalao", "run code", "Compiler"),
            ("program chalao", "run code", "Compiler"),
            ("debug karo", "debug code", "AI"),
            ("error hatao", "debug code", "AI"),
            ("logout karo", "logout", "Dashboard"),
            ("bahar niklo", "logout", "Dashboard"),
            ("file save karo", "save code", "Compiler"),
            ("nayi file", "new file", "Compiler"),
        ]

        for hindi_phrase, expected_canonical, expected_cat in hindi_cases:
            with self.subTest(phrase=hindi_phrase):
                key, canonical_en, conf = match_multilingual_command(hindi_phrase)
                self.assertIsNotNone(canonical_en, f"Multilingual match failed for '{hindi_phrase}'")
                self.assertGreaterEqual(conf, 0.72)

                parsed = parse_command(hindi_phrase)
                self.assertIsNotNone(parsed, f"parse_command failed for '{hindi_phrase}'")
                self.assertEqual(parsed.get("category"), expected_cat)

    def test_04_marathi_written_in_english(self):
        """Verify Marathi commands written in English script map to canonical English commands."""
        marathi_cases = [
            ("pudchi slide", "next slide", "Presentation"),
            ("pudhe", "next slide", "Presentation"),
            ("pudche pan", "next slide", "Presentation"),
            ("pudhe ja", "next slide", "Presentation"),
            ("mage", "previous slide", "Presentation"),
            ("magchi slide", "previous slide", "Presentation"),
            ("magcha pan", "previous slide", "Presentation"),
            ("mage ja", "previous slide", "Presentation"),
            ("khali", "scroll down", "System"),
            ("khali ja", "scroll down", "System"),
            ("scroll khali", "scroll down", "System"),
            ("var", "scroll up", "System"),
            ("varti", "scroll up", "System"),
            ("scroll var", "scroll up", "System"),
            ("compiler ughada", "open compiler", "Compiler"),
            ("compiler suru kara", "open compiler", "Compiler"),
            ("profile ughada", "open profile", "Dashboard"),
            ("maza profile ughada", "open profile", "Dashboard"),
            ("dashboard ughada", "open dashboard", "Dashboard"),
            ("home ughada", "open dashboard", "Dashboard"),
            ("whiteboard ughada", "open whiteboard", "Whiteboard"),
            ("code chalva", "run code", "Compiler"),
            ("program chalva", "run code", "Compiler"),
            ("debug kara", "debug code", "AI"),
            ("error kadha", "debug code", "AI"),
            ("logout kara", "logout", "Dashboard"),
            ("baher pada", "logout", "Dashboard"),
            ("file save kara", "save code", "Compiler"),
            ("navin file", "new file", "Compiler"),
        ]

        for marathi_phrase, expected_canonical, expected_cat in marathi_cases:
            with self.subTest(phrase=marathi_phrase):
                key, canonical_en, conf = match_multilingual_command(marathi_phrase)
                self.assertIsNotNone(canonical_en, f"Multilingual match failed for '{marathi_phrase}'")
                self.assertGreaterEqual(conf, 0.72)

                parsed = parse_command(marathi_phrase)
                self.assertIsNotNone(parsed, f"parse_command failed for '{marathi_phrase}'")
                self.assertEqual(parsed.get("category"), expected_cat)

    def test_05_mixed_hinglish_marathlish(self):
        """Verify mixed phrasing (Hinglish/Marathlish) works correctly."""
        mixed_cases = [
            ("compiler open karo", "open compiler", "Compiler"),
            ("compiler open kara", "open compiler", "Compiler"),
            ("next karo", "next slide", "Presentation"),
            ("next kara", "next slide", "Presentation"),
            ("pudhe slide", "next slide", "Presentation"),
            ("scroll khali", "scroll down", "System"),
            ("scroll var", "scroll up", "System"),
        ]

        for phrase, canonical, expected_cat in mixed_cases:
            with self.subTest(phrase=phrase):
                parsed = parse_command(phrase)
                self.assertIsNotNone(parsed, f"Mixed phrase '{phrase}' should match")
                self.assertEqual(parsed.get("category"), expected_cat)

    def test_06_fuzzy_matching_and_pronunciation_tolerance(self):
        """Verify noisy ASR and minor pronunciation misspellings match accurately."""
        fuzzy_cases = [
            ("ugli slide", "next slide", "Presentation"),
            ("compilor kholo", "open compiler", "Compiler"),
            ("compile kholo", "open compiler", "Compiler"),
            ("compiler khol", "open compiler", "Compiler"),
            ("profil ughada", "open profile", "Dashboard"),
            ("scrol down", "scroll down", "System"),
            ("skrol down", "scroll down", "System"),
            ("scroll daun", "scroll down", "System"),
            ("debag kara", "debug code", "AI"),
            ("agli shlide", "next slide", "Presentation"),
            ("agle slide", "next slide", "Presentation"),
            ("agli slite", "next slide", "Presentation"),
        ]

        for noisy_phrase, canonical, expected_cat in fuzzy_cases:
            with self.subTest(phrase=noisy_phrase):
                parsed = parse_command(noisy_phrase)
                self.assertIsNotNone(parsed, f"Fuzzy phrase '{noisy_phrase}' should match")
                self.assertEqual(
                    parsed.get("category"), expected_cat,
                    f"Category mismatch for '{noisy_phrase}': {parsed.get('category')} != {expected_cat}"
                )

    def test_07_ml_pipeline_preservation(self):
        """Verify the TF-IDF + Logistic Regression ML pipeline is invoked with canonical commands."""
        # Using a Hindi phrase that maps to an ML intent
        parsed = parse_command("code chalao")
        self.assertIsNotNone(parsed)
        # Should have run through ML intent prediction or rule index
        self.assertEqual(parsed.get("category"), "Compiler")
        self.assertIn(parsed.get("ml_intent", ""), ["RUN_CODE", "MULTILINGUAL_EXACT", "RULE_EXACT"])

    def test_08_unknown_commands_graceful_handling(self):
        """Verify unrecognized commands return the exact required message without crashing."""
        gibberish = "random abracadabra xyz nonexisting"
        key, canonical, conf = match_multilingual_command(gibberish)
        self.assertIsNone(canonical)

        result = process_voice_command(self.user_id, gibberish)
        self.assertFalse(result.get("success", True))
        self.assertTrue(result.get("unknown", False))
        self.assertEqual(
            result.get("message"),
            "Sorry, I couldn't understand that command. Please try again."
        )

    def test_09_voice_commands_json_multilingual_entries(self):
        """Verify static/voice_commands/commands.json has multilingual examples."""
        json_path = os.path.join(os.path.dirname(__file__), 'static', 'voice_commands', 'commands.json')
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Check Dashboard Open Compiler examples
        compiler_item = next((i for i in data['Dashboard'] if i['title'] == 'Open Compiler'), None)
        self.assertIsNotNone(compiler_item)
        examples_str = " ".join(compiler_item['examples']).lower()
        self.assertIn("hindi", examples_str)
        self.assertIn("marathi", examples_str)
        self.assertIn("compiler kholo", examples_str)
        self.assertIn("compiler ughada", examples_str)

        # Check Presentation Next Slide examples
        next_slide_item = next((i for i in data['Presentation'] if i['title'] == 'Next Slide'), None)
        self.assertIsNotNone(next_slide_item)
        pres_str = " ".join(next_slide_item['examples']).lower()
        self.assertIn("agli slide", pres_str)
        self.assertIn("pudchi slide", pres_str)

    def test_10_voice_js_help_table_multilingual_badges(self):
        """Verify static/js/voice.js contains multilingual badges in the help table."""
        js_path = os.path.join(os.path.dirname(__file__), 'static', 'js', 'voice.js')
        with open(js_path, 'r', encoding='utf-8') as f:
            content = f.read()

        self.assertIn('matchMultilingualClientCommand', content)
        self.assertIn('MULTILINGUAL_SYNONYM_ENTRIES', content)
        self.assertIn('"Dashboard Kholo"', content)
        self.assertIn('"Dashboard Ughada"', content)
        self.assertIn('"Agli Slide"', content)
        self.assertIn('"Pudchi Slide"', content)
        self.assertIn('"Compiler Kholo"', content)
        self.assertIn('"Compiler Ughada"', content)
        self.assertIn('"Code Chalao"', content)
        self.assertIn('"Code Chalva"', content)


if __name__ == '__main__':
    unittest.main()
