"""
Automated Test Suite for Task 8: Offline ML Intent Classification (TF-IDF + Logistic Regression).
Tests exact commands, synonyms, speech variance, unknown rejection, inference latency,
and end-to-end integration with the Context-Aware Command Router.
"""

import os
import sys
import time
import unittest
import numpy as np

# Ensure root workspace import
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from ml.config import CONFIDENCE_THRESHOLD, CLASSIFIER_PATH, VECTORIZER_PATH
from ml.preprocess import preprocess_text
from ml.predict import predict_intent, load_intent_model
from backend.speech_command import process_voice_command, parse_command, INTENT_TO_COMMAND_MAP


class TestMLIntentClassifier(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Warm up ML model in memory once before running test suite."""
        cls.classifier, cls.vectorizer = load_intent_model()

    def test_01_model_files_exist_and_load(self):
        """Verify that serialized .pkl model and vectorizer exist and load properly."""
        self.assertTrue(os.path.exists(CLASSIFIER_PATH), "intent_classifier.pkl missing")
        self.assertTrue(os.path.exists(VECTORIZER_PATH), "tfidf_vectorizer.pkl missing")
        self.assertIsNotNone(self.classifier)
        self.assertIsNotNone(self.vectorizer)
        print("\n[PASS] Test 01: Model files exist and persistent singleton loaded successfully.")

    def test_02_preprocessing_pipeline(self):
        """Verify lowercasing, whitespace trimming, and preservation of symbols and numbers."""
        test_cases = [
            ("  Open   COMPILER  ", "open compiler"),
            ("NEXT SLIDE!!!", "next slide!!!"),
            ("int x = 10; // set value", "int x = 10; // set value"),
            ("go to slide 5", "go to slide 5"),
            (None, ""),
            ("", "")
        ]
        for inp, expected in test_cases:
            res = preprocess_text(inp)
            self.assertEqual(res, expected, f"Preprocessing failed for: '{inp}'")
        print("[PASS] Test 02: Preprocessing pipeline correctly normalizes tokens.")

    def test_03_exact_command_intent_predictions(self):
        """Test high-confidence classification for standard voice commands."""
        expected_intents = {
            "open dashboard": "OPEN_DASHBOARD",
            "open compiler": "OPEN_COMPILER",
            "open presentation": "OPEN_PRESENTATION",
            "open whiteboard": "OPEN_WHITEBOARD",
            "next slide": "NEXT_SLIDE",
            "previous slide": "PREVIOUS_SLIDE",
            "run code": "RUN_CODE",
            "compile": "COMPILE_CODE",
            "save file": "SAVE_FILE",
            "show errors": "SHOW_ERRORS",
            "hide output": "HIDE_OUTPUT",
            "select pen": "SELECT_PEN",
            "select eraser": "ERASER",
            "draw rectangle": "DRAW_RECTANGLE",
            "draw circle": "DRAW_CIRCLE",
            "undo": "UNDO",
            "redo": "REDO",
            "copy": "COPY",
            "paste": "PASTE",
            "debug code": "DEBUG_CODE"
        }

        for phrase, expected_intent in expected_intents.items():
            intent, conf = predict_intent(phrase)
            self.assertEqual(intent, expected_intent, f"Failed for '{phrase}': got '{intent}' (conf {conf})")
            self.assertGreaterEqual(conf, 0.40, f"Low confidence {conf} for '{phrase}'")

        print(f"[PASS] Test 03: {len(expected_intents)} exact commands accurately predicted.")

    def test_04_synonym_and_variance_generalization(self):
        """Test model generalization on natural synonyms and conversational variations."""
        synonym_cases = [
            ("go to next slide", "NEXT_SLIDE"),
            ("slide forward", "NEXT_SLIDE"),
            ("go to previous slide", "PREVIOUS_SLIDE"),
            ("slide backward", "PREVIOUS_SLIDE"),
            ("execute code", "RUN_CODE"),
            ("start program", "RUN_CODE"),
            ("open code editor", "OPEN_COMPILER"),
            ("interactive whiteboard", "OPEN_WHITEBOARD"),
            ("erase drawing", "ERASER"),
            ("create rectangle", "DRAW_RECTANGLE"),
            ("create circle", "DRAW_CIRCLE"),
            ("display errors", "SHOW_ERRORS"),
            ("start debugging", "DEBUG_CODE"),
            ("save current file", "SAVE_FILE"),
            ("start dictation", "START_DICTATION"),
            ("stop dictation", "STOP_DICTATION"),
            ("pause dictation", "PAUSE_DICTATION"),
            ("resume dictation", "RESUME_DICTATION")
        ]

        for phrase, expected_intent in synonym_cases:
            intent, conf = predict_intent(phrase, threshold=0.40)
            self.assertEqual(intent, expected_intent, f"Synonym failed: '{phrase}' -> '{intent}' (conf {conf})")

        print(f"[PASS] Test 04: {len(synonym_cases)} synonym variations accurately generalized.")

    def test_05_unknown_and_out_of_domain_rejection(self):
        """Verify out-of-domain and low-confidence phrases return UNKNOWN."""
        unknown_queries = [
            "banana elephant computer",
            "what is the weather today",
            "order pizza",
            "play some music",
            "how are you feeling",
            "supercalifragilistic",
            "random words testing"
        ]

        for phrase in unknown_queries:
            intent, conf = predict_intent(phrase, threshold=CONFIDENCE_THRESHOLD)
            self.assertEqual(intent, "UNKNOWN", f"Out of domain query '{phrase}' must be UNKNOWN, got: '{intent}' (conf {conf})")

        print(f"[PASS] Test 05: {len(unknown_queries)} out-of-domain phrases safely classified as UNKNOWN.")

    def test_06_prediction_latency_benchmark(self):
        """Benchmark: predict_intent must execute in < 5ms (Target: sub-5ms)."""
        phrase = "open compiler and run code"
        t0 = time.perf_counter()
        n_iters = 200
        for _ in range(n_iters):
            predict_intent(phrase)
        avg_ms = ((time.perf_counter() - t0) / n_iters) * 1000.0

        print(f"[Latency] Average prediction latency: {avg_ms:.3f} ms (Target: < 5.0 ms)")
        self.assertLess(avg_ms, 5.0, f"Prediction latency {avg_ms:.2f}ms exceeds target 5ms.")
        print("[PASS] Test 06: ML Intent prediction latency verified (< 5ms).")

    def test_07_integrated_command_routing_and_fallback(self):
        """Test process_voice_command hybrid routing (ML Intent + Rule-Based Fallback)."""
        uid = 1
        # 1. High confidence ML route
        res_ml = process_voice_command(uid, "open compiler", recognition_time_ms=50.0)
        self.assertTrue(res_ml.get('success'))
        self.assertEqual(res_ml.get('category'), 'Compiler')

        # 2. Presentation ML route
        res_pres = process_voice_command(uid, "next slide", recognition_time_ms=50.0)
        self.assertTrue(res_pres.get('success'))
        self.assertEqual(res_pres.get('category'), 'Presentation')

        # 3. Dynamic Page Jump Fallback (e.g. 'go to page 7')
        res_page = process_voice_command(uid, "go to page 7", recognition_time_ms=50.0)
        self.assertTrue(res_page.get('success'))
        self.assertEqual(res_page.get('command_type'), 'go_to_page')

        # 4. Unknown query rejection
        res_unk = process_voice_command(uid, "banana elephant computer", recognition_time_ms=50.0)
        self.assertFalse(res_unk.get('success'))

        print("[PASS] Test 07: Hybrid ML + Rule-Based router execution verified.")


if __name__ == '__main__':
    unittest.main()
