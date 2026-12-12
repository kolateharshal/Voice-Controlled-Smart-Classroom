import unittest
import os
import io
import time
import wave
import json
import shutil
import tempfile
import uuid
import numpy as np
from app import create_app
from config import Config
from backend.database import create_user, get_user_by_id
from backend.speech_auth import enroll_voice, verify_speaker_audio
from backend.speech_command import process_voice_command, execute_command, parse_command

class TestVoiceAuthAndDedupRegression(unittest.TestCase):
    """
    Comprehensive Regression Test Suite for:
    1. Voice Authentication and Biometric Speaker Verification (SpeechBrain ECAPA-TDNN)
    2. Duplicate Transcription & Command Execution Prevention
    3. Fail-closed security architecture
    """

    @classmethod
    def setUpClass(cls):
        # Warmup ML Intent model once to avoid first-load latency during testing
        try:
            parse_command("warmup next slide")
        except Exception:
            pass

        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.temp_dir = tempfile.mkdtemp()

        uid_suffix = uuid.uuid4().hex[:8]
        cls.username = f"prof_{uid_suffix}"
        cls.email = f"prof_{uid_suffix}@classroom.edu"
        from werkzeug.security import generate_password_hash
        pwd_hash = generate_password_hash("SecurePass2026!")
        cls.user_id = create_user("Professor X", cls.username, cls.email, pwd_hash)

        # 1. Enroll Professor X with 5 voice samples (real speech fixtures copied to temp_dir when available)
        cls.enrollment_files = []
        fixture_samples = [
            os.path.join(os.path.dirname(__file__), "voice", "user_1", f"sample_{i}.wav")
            for i in range(1, 6)
        ]
        fixture_impostor = os.path.join(os.path.dirname(__file__), "voice", "diff_sample.wav")

        if all(os.path.exists(p) for p in fixture_samples) and os.path.exists(fixture_impostor):
            for i, src in enumerate(fixture_samples):
                dst = os.path.join(cls.temp_dir, f"prof_enroll_{i}.wav")
                shutil.copy2(src, dst)
                cls.enrollment_files.append(dst)

            success = enroll_voice(cls.user_id, cls.enrollment_files)
            assert success, "Enrollment of genuine user failed during test setup"

            # 2. Genuine speaker command sample
            cls.prof_cmd_wav = os.path.join(cls.temp_dir, "prof_cmd_match.wav")
            shutil.copy2(fixture_samples[0], cls.prof_cmd_wav)

            # 3. Impostor speaker command sample (different speaker speech)
            cls.impostor_cmd_wav = os.path.join(cls.temp_dir, "impostor_cmd.wav")
            shutil.copy2(fixture_impostor, cls.impostor_cmd_wav)
        else:
            for i in range(5):
                path = cls._create_distinct_wav(
                    cls.temp_dir,
                    f"prof_enroll_{i}.wav",
                    duration=2.5,
                    base_freq=180.0 + (i * 2.0),
                    harmonics=[360.0, 540.0]
                )
                cls.enrollment_files.append(path)

            success = enroll_voice(cls.user_id, cls.enrollment_files)
            assert success, "Enrollment of genuine user failed during test setup"

            cls.prof_cmd_wav = cls._create_distinct_wav(
                cls.temp_dir,
                "prof_cmd_match.wav",
                duration=2.5,
                base_freq=182.0,
                harmonics=[360.0, 540.0]
            )

            cls.impostor_cmd_wav = cls._create_distinct_wav(
                cls.temp_dir,
                "impostor_cmd.wav",
                duration=2.5,
                base_freq=800.0,
                harmonics=[1600.0, 2400.0]
            )

        # 4. Tiny/corrupted audio sample (<0.35s)
        cls.tiny_audio_wav = cls._create_distinct_wav(
            cls.temp_dir,
            "tiny_sample.wav",
            duration=0.10,
            base_freq=180.0,
            harmonics=[]
        )

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir, ignore_errors=True)

    @staticmethod
    def _create_distinct_wav(folder, filename, duration=2.5, base_freq=180.0, harmonics=None, sample_rate=16000):
        harmonics = harmonics or []
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        audio = 0.5 * np.sin(2 * np.pi * base_freq * t)
        for h in harmonics:
            audio += 0.25 * np.sin(2 * np.pi * h * t)
        audio = (audio / np.max(np.abs(audio))) * 32767
        int16_audio = audio.astype(np.int16)

        path = os.path.join(folder, filename)
        with wave.open(path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(int16_audio.tobytes())
        return path

    def setUp(self):
        self.client = self.app.test_client()

    def _login_session(self, voice_auth_enabled=True):
        with self.client.session_transaction() as sess:
            sess['user_id'] = self.user_id
            sess['username'] = self.username
            sess['logged_in'] = True
            sess['voice_status'] = 'Enrolled'
            sess['voice_auth_enabled'] = voice_auth_enabled
            sess['voice_verified'] = False

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 1: Enrolled user speaks "open compiler" -> Verification succeeds & compiler opens
    # ─────────────────────────────────────────────────────────────────────────
    def test_01_enrolled_user_open_compiler_success(self):
        self._login_session(voice_auth_enabled=True)
        with open(self.prof_cmd_wav, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'open compiler',
            'request_id': f'req_test_01_{int(time.time()*1000)}',
            'audio_file': (io.BytesIO(audio_bytes), 'speech.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        json_data = res.get_json()
        self.assertTrue(json_data.get('authenticated'), "Genuine speaker must be authenticated")
        self.assertTrue(json_data.get('success'), "Command must succeed")
        self.assertEqual(json_data.get('category'), 'Compiler')
        self.assertEqual(json_data.get('redirect_url'), '/dashboard#compiler-section')
        self.assertGreaterEqual(json_data.get('similarity_score'), 0.65)

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 2: Different person speaks "open compiler" -> Verification fails (401 Unauthorized)
    # ─────────────────────────────────────────────────────────────────────────
    def test_02_impostor_open_compiler_rejected(self):
        self._login_session(voice_auth_enabled=True)
        with open(self.impostor_cmd_wav, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'open compiler',
            'request_id': f'req_test_02_{int(time.time()*1000)}',
            'audio_file': (io.BytesIO(audio_bytes), 'speech.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401, "Impostor speaker must be rejected with HTTP 401")
        json_data = res.get_json()
        self.assertFalse(json_data.get('authenticated'))
        self.assertTrue(json_data.get('unauthorized'))
        self.assertIn("Unauthorized Speaker Detected", json_data.get('message', ''))
        self.assertLess(json_data.get('similarity_score', 1.0), 0.65)

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 3: Enrolled user without audio when Voice Auth is ON -> 401 Fail Closed
    # ─────────────────────────────────────────────────────────────────────────
    def test_03_voice_auth_on_without_audio_fails_closed(self):
        self._login_session(voice_auth_enabled=True)
        data = {
            'command': 'open compiler',
            'request_id': f'req_test_03_{int(time.time()*1000)}'
        }
        res = self.client.post('/voice/process_command', data=data)
        self.assertEqual(res.status_code, 401)
        json_data = res.get_json()
        self.assertFalse(json_data.get('authenticated'))
        self.assertTrue(json_data.get('unauthorized'))
        self.assertIn("Audio sample required", json_data.get('message', ''))

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 4: Poor quality / very short audio (<0.35s) -> 401 Retry requested
    # ─────────────────────────────────────────────────────────────────────────
    def test_04_poor_quality_audio_triggers_retry(self):
        self._login_session(voice_auth_enabled=True)
        with open(self.tiny_audio_wav, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'open compiler',
            'request_id': f'req_test_04_{int(time.time()*1000)}',
            'audio_file': (io.BytesIO(audio_bytes), 'speech.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401)
        json_data = res.get_json()
        self.assertTrue(json_data.get('retry'))
        self.assertIn("too short", json_data.get('message', '').lower())

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 5: Single Authoritative Execution for Web Client Navigation
    # ─────────────────────────────────────────────────────────────────────────
    def test_05_web_client_context_skips_os_keypresses(self):
        # When client_context == 'web', backend does not fire OS keys (pyautogui/pynput)
        parsed_next = parse_command("next slide")
        res = execute_command(self.user_id, parsed_next, client_context='web')
        self.assertTrue(res.get('success'))
        self.assertEqual(res.get('command_type'), 'next')
        self.assertIsNone(res.get('controller_result'), "Should not trigger OS controller when client_context='web'")

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 6: Canonical intent deduplication ("next" vs "next slide")
    # ─────────────────────────────────────────────────────────────────────────
    def test_06_canonical_intent_deduplication(self):
        first_res = process_voice_command(self.user_id, "next", client_context='web')
        self.assertTrue(first_res.get('success'))
        self.assertFalse(first_res.get('duplicate', False))

        # Rapidly speaking "next slide" (canonical NAV_NEXT_SLIDE) within 1.8s window must be flagged duplicate
        second_res = process_voice_command(self.user_id, "next slide", client_context='web')
        self.assertTrue(second_res.get('duplicate', False), "Canonical intent must debounce rapid equivalent commands")

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 7: Idempotency with unique request_id
    # ─────────────────────────────────────────────────────────────────────────
    def test_07_request_id_idempotency_caching(self):
        req_id = f"test_idempotent_{uuid.uuid4().hex}"
        res1 = process_voice_command(self.user_id, "open dashboard", client_context='web', request_id=req_id)
        self.assertTrue(res1.get('success'))
        self.assertEqual(res1.get('category'), 'Dashboard')

        # Resending with identical request_id returns cached idempotent response flagged duplicate
        res2 = process_voice_command(self.user_id, "open dashboard", client_context='web', request_id=req_id)
        self.assertTrue(res2.get('success'))
        self.assertTrue(res2.get('duplicate'), "Idempotent request_id replay must be flagged duplicate")
        self.assertEqual(res2.get('message'), "Command already executed")
        self.assertEqual(res2.get('category'), res1.get('category'))
        self.assertEqual(res2.get('target'), res1.get('target'))

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 8: Fail closed on model or verification exception
    # ─────────────────────────────────────────────────────────────────────────
    def test_08_fail_closed_on_verification_exception(self):
        self._login_session(voice_auth_enabled=True)
        with open(self.prof_cmd_wav, 'rb') as f:
            audio_bytes = f.read()

        import unittest.mock as mock
        with mock.patch('backend.speech_auth.verify_speaker_audio', side_effect=RuntimeError("SpeechBrain Model Crashed")):
            data = {
                'command': 'open whiteboard',
                'request_id': f'req_test_08_{int(time.time()*1000)}',
                'audio_file': (io.BytesIO(audio_bytes), 'speech.wav')
            }
            res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
            self.assertEqual(res.status_code, 401, "Exceptions must fail closed with 401")
            json_data = res.get_json()
            self.assertFalse(json_data.get('authenticated'))
            self.assertIn("error", json_data.get('message', '').lower())

    # ─────────────────────────────────────────────────────────────────────────
    # REGRESSION TEST 9: All core categories recognized correctly
    # ─────────────────────────────────────────────────────────────────────────
    def test_09_all_categories_recognized(self):
        test_commands = {
            "open compiler": ("Compiler", "/dashboard#compiler-section"),
            "open whiteboard": ("Whiteboard", "/whiteboard"),
            "open dashboard": ("Dashboard", "/dashboard"),
            "open presentation": ("Presentation", None),
            "debug code": ("AI", None)
        }
        for cmd, (cat, redirect) in test_commands.items():
            parsed = parse_command(cmd)
            self.assertIsNotNone(parsed, f"Command '{cmd}' should be parsed")
            self.assertEqual(parsed.get('category'), cat)
            if redirect:
                self.assertEqual(parsed.get('target'), redirect)

if __name__ == '__main__':
    unittest.main()
