"""
Automated Test Suite for Task 9: Non-Destructive Voice Command Reference Sidebar.
Validates:
1. commands.json JSON integrity, required categories, and item schema.
2. Frontend asset files existence (voice_commands/ and static/).
3. Search filtering logic & execution speed (< 10ms).
4. Template integration in templates/base.html.
"""

import os
import sys
import json
import time
import unittest

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
VOICE_CMD_DIR = os.path.join(BASE_DIR, 'voice_commands')
COMMANDS_JSON_PATH = os.path.join(VOICE_CMD_DIR, 'commands.json')
STATIC_JSON_PATH = os.path.join(BASE_DIR, 'static', 'voice_commands', 'commands.json')


class TestVoiceCommandSidebar(unittest.TestCase):

    def test_01_commands_json_schema_and_integrity(self):
        """Verify commands.json exists, is valid JSON, and adheres to schema."""
        self.assertTrue(os.path.exists(COMMANDS_JSON_PATH), "voice_commands/commands.json must exist")
        self.assertTrue(os.path.exists(STATIC_JSON_PATH), "static/voice_commands/commands.json must exist")

        with open(COMMANDS_JSON_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Required Top-level Categories
        required_categories = [
            "Dashboard",
            "Coding Commands",
            "Presentation",
            "Whiteboard",
            "Authentication & System"
        ]

        for cat in required_categories:
            self.assertIn(cat, data, f"Required category '{cat}' missing from commands.json")

        # Validate Coding Commands sub-categories
        coding_subcats = ["File", "Execution", "Dictation", "Editor", "Cursor", "Diagnostics"]
        for sub in coding_subcats:
            self.assertIn(sub, data["Coding Commands"], f"Coding subcategory '{sub}' missing")

        # Validate command items
        total_commands = 0
        def check_items(items, category_name):
            nonlocal total_commands
            for item in items:
                total_commands += 1
                self.assertIn('title', item, f"Missing title in {category_name}")
                self.assertIn('intent', item, f"Missing intent in {category_name}: {item.get('title')}")
                self.assertIn('examples', item, f"Missing examples in {category_name}: {item.get('title')}")
                self.assertIsInstance(item['examples'], list)
                self.assertGreaterEqual(len(item['examples']), 1, f"Examples empty for {item.get('title')}")

        for k, v in data.items():
            if isinstance(v, list):
                check_items(v, k)
            elif isinstance(v, dict):
                for sub_k, sub_v in v.items():
                    check_items(sub_v, f"{k} > {sub_k}")

        print(f"\n[PASS] Test 01: commands.json validated ({total_commands} total voice commands across all categories).")

    def test_02_component_files_exist(self):
        """Verify all required component files exist in voice_commands/ and static/."""
        expected_files = [
            os.path.join(VOICE_CMD_DIR, 'commands.json'),
            os.path.join(VOICE_CMD_DIR, 'VoiceCommandSidebar.js'),
            os.path.join(VOICE_CMD_DIR, 'VoiceCommandSidebar.jsx'),
            os.path.join(VOICE_CMD_DIR, 'VoiceCommandSidebar.css'),
            os.path.join(VOICE_CMD_DIR, 'commandSearch.js'),
            os.path.join(VOICE_CMD_DIR, 'commandHistory.js'),
            os.path.join(VOICE_CMD_DIR, 'README.md'),
            os.path.join(BASE_DIR, 'static', 'js', 'VoiceCommandSidebar.js'),
            os.path.join(BASE_DIR, 'static', 'js', 'commandSearch.js'),
            os.path.join(BASE_DIR, 'static', 'js', 'commandHistory.js'),
            os.path.join(BASE_DIR, 'static', 'css', 'VoiceCommandSidebar.css')
        ]

        for filepath in expected_files:
            self.assertTrue(os.path.exists(filepath), f"Required file missing: {filepath}")

        print(f"[PASS] Test 02: All {len(expected_files)} component and static files exist.")

    def test_03_search_filtering_logic_and_speed(self):
        """Benchmark and test search filtering across titles, intents, and phrases."""
        with open(COMMANDS_JSON_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Flatten commands
        all_commands = []
        for k, v in data.items():
            if isinstance(v, list):
                all_commands.extend(v)
            elif isinstance(v, dict):
                for sub_v in v.values():
                    all_commands.extend(sub_v)

        def search(query):
            tokens = query.lower().split()
            return [
                cmd for cmd in all_commands
                if all(
                    t in f"{cmd.get('title','')} {cmd.get('intent','')} {cmd.get('category','')} {' '.join(cmd.get('examples',[]))}".lower()
                    for t in tokens
                )
            ]

        # Test Search Accuracy
        res_compile = search("compile")
        self.assertGreaterEqual(len(res_compile), 1)
        self.assertTrue(any(c['intent'] in ('COMPILE_CODE', 'RUN_CODE') for c in res_compile))

        res_slide = search("slide")
        self.assertGreaterEqual(len(res_slide), 4)

        res_eraser = search("eraser")
        self.assertGreaterEqual(len(res_eraser), 1)

        # Benchmark Latency (< 10ms)
        t0 = time.perf_counter()
        n_iters = 500
        for _ in range(n_iters):
            search("next slide")
            search("execute code")
            search("eraser")
        avg_ms = ((time.perf_counter() - t0) / (n_iters * 3)) * 1000.0

        print(f"[Latency] Search filtering execution latency: {avg_ms:.4f} ms (Target: < 10.0 ms)")
        self.assertLess(avg_ms, 10.0, "Search latency must be sub-10ms")
        print("[PASS] Test 03: Search filtering accuracy and latency verified.")

    def test_04_template_integration(self):
        """Verify templates/base.html includes VoiceCommandSidebar stylesheet and scripts."""
        base_html_path = os.path.join(BASE_DIR, 'templates', 'base.html')
        with open(base_html_path, 'r', encoding='utf-8') as f:
            content = f.read()

        self.assertIn('VoiceCommandSidebar.css', content, "VoiceCommandSidebar.css missing from base.html")
        self.assertIn('commandSearch.js', content, "commandSearch.js missing from base.html")
        self.assertIn('commandHistory.js', content, "commandHistory.js missing from base.html")
        self.assertIn('VoiceCommandSidebar.js', content, "VoiceCommandSidebar.js missing from base.html")
        print("[PASS] Test 04: Template integration into templates/base.html verified.")


if __name__ == '__main__':
    unittest.main()
