"""
Unit and Integration Tests for Presentation Controller and Single-Action Slide Navigation Guarantee.
Tests:
1. PresentationController single pulse dispatch & 1.5s debounce.
2. Rapid repeated command rejection (prevents +4 slide jump bug).
3. Thread-safe execution under concurrent thread stress.
4. Voice command intent-based deduplication across phrasing variations ("next" vs "next slide").
"""

import sys
import os
import time
import unittest
import threading

# Add workspace to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.presentation_controller import PresentationController, get_presentation_controller
from backend.speech_command import process_voice_command, parse_command, _last_execution_cache, _dedup_lock


class TestPresentationController(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Warm up ML Intent classifier once so it doesn't skew cooldown timing
        from ml.predict import predict_intent
        predict_intent("next")

    def setUp(self):
        self.controller = PresentationController(cooldown_sec=1.5)
        # Clear deduplication cache
        with _dedup_lock:
            _last_execution_cache.clear()

    def test_01_single_slide_advance(self):
        """Test exactly one slide advance executes."""
        res = self.controller.next_slide(source="unit_test")
        self.assertTrue(res.get("success"))
        self.assertTrue(res.get("executed"))
        self.assertFalse(res.get("ignored"))
        self.assertEqual(res.get("action"), "next_slide")

    def test_02_debounce_rapid_repeated_calls(self):
        """Verify that rapid repeated calls within 1.5s cooldown are ignored (no +4 slide skipping)."""
        # First call: executes
        res1 = self.controller.next_slide(source="unit_test")
        self.assertTrue(res1.get("executed"))
        self.assertFalse(res1.get("ignored"))

        # Immediate repeated calls (simulating duplicate callbacks / audio buffering)
        for i in range(5):
            res_dup = self.controller.next_slide(source=f"dup_test_{i}")
            self.assertTrue(res_dup.get("success"))
            self.assertFalse(res_dup.get("executed"), f"Duplicate call #{i} should NOT execute!")
            self.assertTrue(res_dup.get("ignored"), f"Duplicate call #{i} must be ignored!")
            self.assertEqual(res_dup.get("reason"), "cooldown_active")

        # After cooldown reset, execution is allowed again
        self.controller.reset_cooldown()
        res_after = self.controller.next_slide(source="unit_test_after_cooldown")
        self.assertTrue(res_after.get("executed"))
        self.assertFalse(res_after.get("ignored"))

    def test_03_previous_slide_debounce(self):
        """Verify previous slide debounce works identically."""
        res1 = self.controller.previous_slide(source="unit_test")
        self.assertTrue(res1.get("executed"))

        res_dup = self.controller.previous_slide(source="unit_test")
        self.assertFalse(res_dup.get("executed"))
        self.assertTrue(res_dup.get("ignored"))

    def test_04_thread_safety_concurrent_calls(self):
        """Verify thread safety: 20 simultaneous threads attempting next_slide result in exactly 1 execution."""
        executed_count = 0
        ignored_count = 0
        lock = threading.Lock()

        def worker():
            nonlocal executed_count, ignored_count
            res = self.controller.next_slide(source="thread_worker")
            with lock:
                if res.get("executed"):
                    executed_count += 1
                if res.get("ignored"):
                    ignored_count += 1

        threads = [threading.Thread(target=worker) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(executed_count, 1, "Exactly one thread must execute next_slide!")
        self.assertEqual(ignored_count, 19, "All 19 concurrent duplicate calls must be debounced!")

    def test_05_speech_command_cross_phrase_deduplication(self):
        """
        Verify that speech command pipeline debounces phrasing variants of the same intent:
        'next' followed immediately by 'next slide' must execute only once!
        """
        user_id = 9999
        # First utterance: "next"
        res1 = process_voice_command(user_id, "next")
        self.assertTrue(res1.get("success"))
        self.assertFalse(res1.get("duplicate", False))

        # Second utterance within 1.8s: "next slide" (different wording, same intent!)
        res2 = process_voice_command(user_id, "next slide")
        self.assertTrue(res2.get("success"))
        self.assertTrue(res2.get("duplicate", False), "Cross-phrasing 'next slide' after 'next' must be debounced!")

    def test_06_speech_command_cross_phrase_previous_deduplication(self):
        """Verify previous slide cross-phrase deduplication ('previous' then 'previous slide')."""
        user_id = 9998
        res1 = process_voice_command(user_id, "previous")
        self.assertTrue(res1.get("success"))
        self.assertFalse(res1.get("duplicate", False))

        res2 = process_voice_command(user_id, "previous slide")
        self.assertTrue(res2.get("success"))
        self.assertTrue(res2.get("duplicate", False))


if __name__ == '__main__':
    unittest.main()
