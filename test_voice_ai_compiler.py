"""
Unit Test Suite for Voice-Controlled Smart Classroom — Voice Control AI Compiler Integration.
Verifies command intent classification, mapping, and voice execution flow for Navigation,
Compiler Execution, and AI Debugging workflows.
"""

import unittest
import sys
import os

# Add root directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.speech_command import PREDEFINED_COMMANDS, process_voice_command

class TestVoiceAICompilerIntegration(unittest.TestCase):
    def setUp(self):
        from backend.speech_command import _last_execution_cache
        _last_execution_cache.clear()

    def test_01_navigation_commands_mapping(self):
        """Test Navigation voice commands in PREDEFINED_COMMANDS."""
        nav_commands = [
            "open dashboard",
            "go to dashboard",
            "open compiler",
            "go to compiler",
            "open whiteboard",
            "go to whiteboard",
            "open presentation",
            "open profile",
            "go to profile",
            "go to top",
            "go to bottom",
            "scroll up",
            "scroll down",
        ]

        for cmd in nav_commands:
            self.assertIn(cmd, PREDEFINED_COMMANDS, f"Navigation command '{cmd}' missing from PREDEFINED_COMMANDS")

    def test_02_compiler_commands_mapping(self):
        """Test Compiler voice commands and variations in PREDEFINED_COMMANDS."""
        compiler_commands = [
            ("run code", "run"),
            ("compile code", "run"),
            ("execute program", "run"),
            ("run program", "run"),
            ("compile", "run"),
            ("execute code", "run"),
            ("start program", "run"),
            ("clear output", "clear_terminal"),
            ("remove output", "clear_terminal"),
            ("erase output", "clear_terminal"),
            ("clear code", "clear"),
            ("save code", "save"),
            ("new file", "new_file"),
            ("open file", "open_history"),
            ("focus compiler", "/dashboard#compiler-section"),
            ("focus input", "/dashboard#compiler-section"),
        ]

        for cmd, expected_type_or_target in compiler_commands:
            self.assertIn(cmd, PREDEFINED_COMMANDS, f"Compiler command '{cmd}' missing")
            entry = PREDEFINED_COMMANDS[cmd]
            self.assertTrue(entry.get('command_type') == expected_type_or_target or entry.get('target') == expected_type_or_target)

    def test_03_ai_debug_commands_mapping(self):
        """Test AI Debug voice commands and variations in PREDEFINED_COMMANDS."""
        ai_commands = [
            ("debug code", "debug"),
            ("debug using ai", "debug"),
            ("fix code", "debug"),
            ("analyze error", "debug"),
            ("generate fix", "debug"),
            ("ai debug", "debug"),
            ("show suggestion", "show_suggestion"),
            ("show ai debug", "show_suggestion"),
            ("apply fix", "apply_fix"),
            ("use fix", "apply_fix"),
            ("replace code", "apply_fix"),
            ("accept suggestion", "apply_fix"),
            ("dismiss suggestion", "hide_suggestion"),
            ("hide ai debug", "hide_suggestion"),
        ]

        for cmd, expected_type in ai_commands:
            self.assertIn(cmd, PREDEFINED_COMMANDS, f"AI Debug command '{cmd}' missing")
            entry = PREDEFINED_COMMANDS[cmd]
            self.assertEqual(entry.get('category'), 'AI')
            self.assertEqual(entry.get('command_type'), expected_type)

    def test_04_process_voice_command_backend_execution(self):
        """Test process_voice_command backend parser for AI Debug & Compiler actions."""
        res_run = process_voice_command(1, "run code")
        self.assertTrue(res_run['success'])
        self.assertEqual(res_run['category'], 'Compiler')
        self.assertEqual(res_run['command_type'], 'run')

        res_debug = process_voice_command(1, "debug code")
        self.assertTrue(res_debug['success'])
        self.assertEqual(res_debug['category'], 'AI')
        self.assertEqual(res_debug['command_type'], 'debug')

        res_apply = process_voice_command(1, "apply fix")
        self.assertTrue(res_apply['success'])
        self.assertEqual(res_apply['category'], 'AI')
        self.assertEqual(res_apply['command_type'], 'apply_fix')

        res_hide = process_voice_command(1, "hide ai debug")
        self.assertTrue(res_hide['success'])
        self.assertEqual(res_hide['category'], 'AI')
        self.assertEqual(res_hide['command_type'], 'hide_suggestion')

if __name__ == '__main__':
    unittest.main()
