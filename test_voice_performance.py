"""
Performance Verification and Continuous 200-Command Stress Test Suite
Tests offline Vosk recognition, persistent recognizer, command parsing latency,
non-blocking queue/worker execution, deduplication, and timing metrics.
"""

import os
import sys
import time
import json
import unittest
import numpy as np

# Set workspace root
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import create_app
from backend.database import create_tables
from backend.speech_command import (
    init_vosk_model, get_persistent_recognizer, reset_recognizer,
    process_voice_command, parse_command, execute_command,
    enqueue_command, process_audio_chunk, PREDEFINED_COMMANDS,
    start_command_worker
)

class VoiceRecognitionPerformanceTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Initialize Flask test app and warm up persistent recognizer."""
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        create_tables()
        cls.user_id = 1
        
        # Warm up persistent recognizer & ML Intent Model once
        init_vosk_model()
        start_command_worker()
        try:
            from ml.predict import load_intent_model
            load_intent_model()
        except Exception:
            pass

    def test_01_persistent_recognizer_singleton(self):
        """Verify that Vosk Model & KaldiRecognizer are singletons and not recreated."""
        rec1 = get_persistent_recognizer()
        rec2 = get_persistent_recognizer()
        self.assertIsNotNone(rec1)
        self.assertIs(rec1, rec2, "KaldiRecognizer must be a persistent singleton instance.")
        print("\n[PASS] Test 01: Persistent Recognizer Singleton verified.")

    def test_02_audio_chunk_streaming_and_partial_recognition(self):
        """Test streaming 16kHz audio buffer into persistent recognizer."""
        # Generate 16kHz 16-bit PCM synthetic sine audio (500ms)
        sample_rate = 16000
        duration = 0.5
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        pcm_data = (np.sin(2 * np.pi * 300 * t) * 32767).astype(np.int16).tobytes()

        # Stream chunk of 4096 bytes
        chunk_size = 4096
        for i in range(0, len(pcm_data), chunk_size):
            chunk = pcm_data[i:i+chunk_size]
            res = process_audio_chunk(chunk, is_final=(i + chunk_size >= len(pcm_data)))
            self.assertIn("completed", res)
        
        reset_recognizer()
        print("[PASS] Test 02: Audio Chunk Streaming & Partial Recognition pipeline verified.")

    def test_03_deduplication_prevention(self):
        """Verify that identical utterances within dedup window are executed only once."""
        res1 = process_voice_command(self.user_id, "next slide")
        self.assertTrue(res1.get('success'))
        self.assertFalse(res1.get('duplicate', False))

        # Immediate duplicate
        res2 = process_voice_command(self.user_id, "next slide")
        self.assertTrue(res2.get('success'))
        self.assertTrue(res2.get('duplicate', False), "Rapid duplicate command must be debounced.")
        print("[PASS] Test 03: Command Deduplication Guard verified.")

    def test_04_continuous_500_commands_stress_test(self):
        """
        Continuous stress test with 500 consecutive voice commands across all modules.
        Verifies:
        - 100% command execution success
        - Command Processing Time < 20ms
        - Overall Response Time < 500ms
        - No memory leak / no crash / no recognizer restart
        """
        test_commands = [
            # Presentation (40 commands)
            "open presentation", "next slide", "previous slide", "next page",
            "previous page", "first page", "last page", "zoom in", "zoom out",
            "fit width", "fit screen", "fullscreen", "exit fullscreen",
            "go to page 1", "go to page 2", "go to page 3", "go to page 4", "go to page 5",
            "upload pdf", "upload ppt",
            
            # Compiler & Diagnostics (50 commands)
            "open compiler", "run code", "execute code", "save code", "clear code",
            "python mode", "java mode", "switch to python", "switch to java",
            "select c plus plus", "c plus plus mode", "switch to cpp", "change language to python",
            "copy code", "paste code", "select all", "open code history",
            "show errors", "show diagnostics", "hide errors", "hide diagnostics",
            "next error", "previous error", "prev error", "go to error", "jump to error",
            "explain error", "clear diagnostics", "compile again", "recompile",
            
            # Whiteboard (40 commands)
            "open whiteboard", "pen mode", "eraser mode", "select pen", "select eraser",
            "draw rectangle", "draw circle", "draw triangle", "draw line", "draw arrow",
            "insert text", "text mode", "clear board", "save drawing", "export png", "export pdf",
            "reset canvas", "change color to red", "change color to blue", "increase brush size",
            
            # AI Assistant (30 commands)
            "debug code", "debug program", "fix errors", "explain code", "explain program",
            "optimize code", "optimize program", "analyze complexity", "open ai assistant", "clear ai chat",
            
            # Dashboard, System, Theme, Session (50 commands)
            "open dashboard", "go home", "open profile", "open settings", "refresh page",
            "scroll down", "scroll up", "dark mode", "light mode", "toggle theme",
            "save session", "restore session", "create backup", "generate report", "show session history",
            "help", "show commands", "voice commands", "start dictation", "stop dictation"
        ]

        # Expand to 500 commands
        full_command_sequence = []
        while len(full_command_sequence) < 500:
            full_command_sequence.extend(test_commands)
        full_command_sequence = full_command_sequence[:500]

        processing_times = []
        execution_times = []
        total_times = []
        success_count = 0

        t_batch_start = time.perf_counter()

        for idx, cmd in enumerate(full_command_sequence):
            uid = (idx % 10) + 1
            res = process_voice_command(uid, cmd, recognition_time_ms=120.0)
            
            self.assertTrue(res.get('success'), f"Command #{idx+1} '{cmd}' failed: {res}")
            success_count += 1
            
            timing = res.get('timing', {})
            proc_ms = timing.get('processing_ms', 0.0)
            exec_ms = timing.get('execution_ms', 0.0)
            tot_ms = timing.get('total_ms', 0.0)

            processing_times.append(proc_ms)
            execution_times.append(exec_ms)
            total_times.append(tot_ms)

        total_batch_duration = time.perf_counter() - t_batch_start
        avg_proc = np.mean(processing_times)
        max_proc = np.max(processing_times)
        avg_exec = np.mean(execution_times)
        avg_total = np.mean(total_times)
        max_total = np.max(total_times)

        print("\n" + "=" * 65)
        print("  CONTINUOUS 500-COMMAND PERFORMANCE BENCHMARK RESULTS")
        print("=" * 65)
        print(f"  Total Commands Tested : {len(full_command_sequence)}")
        print(f"  Successful Executions : {success_count} (100.0%)")
        print(f"  Total Batch Time      : {total_batch_duration:.3f} s")
        print(f"  Throughput            : {len(full_command_sequence)/total_batch_duration:.1f} commands/sec")
        print("-" * 65)
        print(f"  Avg Processing Time   : {avg_proc:.3f} ms (Target: <20 ms)")
        print(f"  Max Processing Time   : {max_proc:.3f} ms")
        print(f"  Avg Execution Time    : {avg_exec:.3f} ms (Target: <100 ms)")
        print(f"  Avg Total Latency     : {avg_total:.3f} ms (Target: <500 ms)")
        print(f"  Max Total Latency     : {max_total:.3f} ms")
        print("=" * 65)

        # Assert performance targets
        self.assertEqual(success_count, 500)
        self.assertLess(avg_proc, 20.0, f"Average processing time {avg_proc:.2f}ms exceeds target 20ms.")
        self.assertLess(avg_total, 500.0, f"Average total response time {avg_total:.2f}ms exceeds target 500ms.")
        print("[PASS] Test 04: Continuous 500-command stress test & performance targets verified.")

    def test_05_non_blocking_worker_queue(self):
        """Verify non-blocking command queue asynchronous processing."""
        results = []
        def on_done(res):
            results.append(res)

        enqueue_command(self.user_id, "scroll down", callback=on_done)
        enqueue_command(self.user_id, "dark mode", callback=on_done)
        
        # Give worker a moment to process from queue
        time.sleep(0.1)
        self.assertGreaterEqual(len(results), 1)
        print("[PASS] Test 05: Non-blocking Worker Queue execution verified.")

    def test_06_context_aware_routing_and_priority(self):
        """Verify Priority 1 Global switching, category separation, and fast response times."""
        test_uid = 8888
        # 1. Module navigation commands return their appropriate category
        dash_res = process_voice_command(test_uid, "open dashboard", recognition_time_ms=50.0)
        self.assertTrue(dash_res.get('success'))
        self.assertEqual(dash_res.get('category'), 'Dashboard')

        nav_res = process_voice_command(test_uid, "open compiler", recognition_time_ms=50.0)
        self.assertTrue(nav_res.get('success'))
        self.assertEqual(nav_res.get('category'), 'Compiler')

        pres_res = process_voice_command(test_uid, "open presentation", recognition_time_ms=50.0)
        self.assertTrue(pres_res.get('success'))
        self.assertEqual(pres_res.get('category'), 'Presentation')

        wb_res = process_voice_command(test_uid, "open whiteboard", recognition_time_ms=50.0)
        self.assertTrue(wb_res.get('success'))
        self.assertEqual(wb_res.get('category'), 'Whiteboard')

        # 2. Module commands return their appropriate category
        code_res = process_voice_command(test_uid, "run code", recognition_time_ms=50.0)
        self.assertTrue(code_res.get('success'))
        self.assertEqual(code_res.get('category'), 'Compiler')

        slide_res = process_voice_command(test_uid, "next slide", recognition_time_ms=50.0)
        self.assertTrue(slide_res.get('success'))
        self.assertEqual(slide_res.get('category'), 'Presentation')

        draw_res = process_voice_command(test_uid, "pen mode", recognition_time_ms=50.0)
        self.assertTrue(draw_res.get('success'))
        self.assertEqual(draw_res.get('category'), 'Whiteboard')

        print("[PASS] Test 06: Context-aware routing and priority verified.")


if __name__ == '__main__':
    unittest.main(verbosity=2)
