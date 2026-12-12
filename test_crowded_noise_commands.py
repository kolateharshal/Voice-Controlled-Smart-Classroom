"""
Test Suite: Background Noise & Crowded Environment Voice Command Recognition
Validates that conversational hesitation, ambient preambles/postambles,
embedded whole-word commands, and filler words do not cause commands to get stuck.
"""

import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.speech_command import process_voice_command, parse_command

class TestCrowdedNoiseCommands(unittest.TestCase):
    def test_01_noisy_preambles(self):
        """Commands with ambient introductory or conversational filler words."""
        cases = [
            ("okay next slide", ["next", "slide"]),
            ("so scroll down", ["scroll_down", "scroll"]),
            ("hey run code", ["run", "run_code"]),
            ("um dark mode", ["dark", "dark_mode"]),
            ("well open compiler", ["navigate", "compiler"]),
            ("yeah previous slide", ["prev", "slide"]),
            ("hello switch to python", ["python", "set_lang"]),
        ]
        for utterance, exp_tokens in cases:
            res = parse_command(utterance)
            self.assertIsNotNone(res, f"Failed to parse: '{utterance}'")
            all_values = " ".join(str(v) for v in res.values())
            matched = any(token in all_values for token in exp_tokens)
            self.assertTrue(matched, f"Mismatch for '{utterance}': got {res}")

    def test_02_noisy_postambles(self):
        """Commands with conversational trailing words or crowd noise."""
        cases = [
            ("next slide please", ["next", "slide"]),
            ("scroll down guys", ["scroll_down", "scroll"]),
            ("save code now", ["save", "save_code"]),
            ("zoom in please", ["zoom_in"]),
            ("light mode yeah", ["light", "light_mode"]),
            ("zoom out now", ["zoom_out"]),
        ]
        for utterance, exp_tokens in cases:
            res = parse_command(utterance)
            self.assertIsNotNone(res, f"Failed to parse: '{utterance}'")
            all_values = " ".join(str(v) for v in res.values())
            matched = any(token in all_values for token in exp_tokens)
            self.assertTrue(matched, f"Mismatch for '{utterance}': got {res}")

    def test_03_embedded_commands_in_crowded_talk(self):
        """Commands embedded in longer conversational classroom sentences."""
        cases = [
            ("students please next slide right now", ["next", "slide"]),
            ("okay class so scroll down here", ["scroll_down", "scroll"]),
            ("hey everyone let's run code now", ["run", "run_code"]),
            ("can you please switch to java mode", ["java", "set_lang"]),
        ]
        for utterance, exp_tokens in cases:
            res = parse_command(utterance)
            self.assertIsNotNone(res, f"Failed to parse: '{utterance}'")
            all_values = " ".join(str(v) for v in res.values())
            matched = any(token in all_values for token in exp_tokens)
            self.assertTrue(matched, f"Mismatch for '{utterance}': got {res}")

    def test_04_dynamic_page_jumps_with_noise(self):
        """Dynamic slide numbers spoken with noise or conversational words."""
        cases = [
            ("okay go to page 3", 3),
            ("please slide 4", 4),
            ("so go to slide five", 5),
            ("page two now", 2),
        ]
        for utterance, exp_page in cases:
            res = parse_command(utterance)
            self.assertIsNotNone(res, f"Failed to parse: '{utterance}'")
            self.assertEqual(res.get("category"), "Presentation")
            self.assertEqual(res.get("page"), exp_page)

    def test_05_process_voice_command_end_to_end(self):
        """Ensure full execution result returns success=True for noisy inputs."""
        res = process_voice_command(user_id=1, raw_input_text="students please next slide now")
        self.assertTrue(res.get("success"), f"Execution failed: {res}")
        self.assertEqual(res.get("category"), "Presentation")
        self.assertIn("next", str(res.get("command_type", res.get("action"))))

if __name__ == '__main__':
    unittest.main()
