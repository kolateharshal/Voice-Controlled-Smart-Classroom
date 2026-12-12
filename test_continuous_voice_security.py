import unittest
import os
import io
import time
import wave
import json
import shutil
import tempfile
import numpy as np
from app import create_app
from config import Config
from backend.database import create_user, save_voice_profile
from backend.speech_auth import generate_embedding, cache_speaker_embedding, enroll_voice

class TestContinuousVoiceSecurity(unittest.TestCase):
    """
    End-to-End Verification of Continuous Speaker Biometric Protection for Voice Commands:
    Scenario 1: Registered user logs in. Same user gives command -> Command executes.
    Scenario 2: Registered user logs in. Another person's voice gives command -> Command rejected (401).
    Scenario 3: Different registered user speaks while user A is logged in -> Command rejected (401).
    Scenario 4: User logs out. Voice command given -> HTTP 401 Unauthorized / redirect to /login.
    Scenario 5: User logs in again. Voice matches -> Commands execute normally.
    Scenario 6: Missing audio file rejected with 401.
    """

    @classmethod
    def setUpClass(cls):
        import uuid
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.temp_dir = tempfile.mkdtemp()

        uid_suffix = uuid.uuid4().hex[:8]
        # User A (Alice)
        cls.user_a_name = f"alice_{uid_suffix}"
        cls.user_a_email = f"alice_{uid_suffix}@classroom.edu"
        from werkzeug.security import generate_password_hash
        pwd_hash = generate_password_hash("TestPassword123!")
        cls.user_a_id = create_user("Alice Smith", cls.user_a_name, cls.user_a_email, pwd_hash)

        # User B (Bob)
        cls.user_b_name = f"bob_{uid_suffix}"
        cls.user_b_email = f"bob_{uid_suffix}@classroom.edu"
        cls.user_b_id = create_user("Bob Jones", cls.user_b_name, cls.user_b_email, pwd_hash)


        # Create distinct synthesized voice samples
        cls.voice_a_path = cls._create_distinct_wav(cls.temp_dir, "voice_a.wav", base_freq=180.0, harmonics=[360.0, 540.0])
        cls.voice_b_path = cls._create_distinct_wav(cls.temp_dir, "voice_b.wav", base_freq=380.0, harmonics=[760.0, 1140.0])
        cls.intruder_voice_path = cls._create_distinct_wav(cls.temp_dir, "intruder.wav", base_freq=800.0, harmonics=[1600.0, 2400.0])

        # Enroll User A with voice A samples
        samples_a = [
            cls._create_distinct_wav(cls.temp_dir, f"a_sample_{i}.wav", base_freq=180.0 + i * 2.0, harmonics=[360.0, 540.0])
            for i in range(3)
        ]
        enroll_voice(cls.user_a_id, samples_a)

        # Enroll User B with voice B samples
        samples_b = [
            cls._create_distinct_wav(cls.temp_dir, f"b_sample_{i}.wav", base_freq=380.0 + i * 2.0, harmonics=[760.0, 1140.0])
            for i in range(3)
        ]
        enroll_voice(cls.user_b_id, samples_b)

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def setUp(self):
        self.client = self.app.test_client()

    @classmethod
    def _create_distinct_wav(cls, temp_dir, filename, base_freq=220.0, harmonics=None, duration=2.5, sr=16000):
        t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
        signal = (
            1.0 * np.sin(2 * np.pi * base_freq * t) +
            0.6 * np.sin(2 * np.pi * (base_freq * 2.8) * t) +
            0.3 * np.sin(2 * np.pi * (base_freq * 5.2) * t) +
            0.15 * np.sin(2 * np.pi * (base_freq * 7.5) * t)
        )
        env = 0.5 * (1.0 + np.sin(2 * np.pi * 3.0 * t))
        env = np.clip(env, 0.1, 1.0)
        speech = signal * env * 0.45
        speech = np.clip(speech, -0.95, 0.95)
        audio_int16 = (speech * 32767.0).astype(np.int16)

        path = os.path.join(temp_dir, filename)
        with wave.open(path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(audio_int16.tobytes())
        return path


    def _login_user(self, user_id, username):
        with self.client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['username'] = username
            sess['name'] = username
            sess['email'] = f"{username}@classroom.edu"
            sess['voice_verified'] = True
            sess['voice_auth_enabled'] = True
            sess['voice_borderline_retry'] = 0
            sess['login_timestamp'] = time.time()
            sess['voice_auth_timestamp'] = time.time()
            sess['active_speaker_id'] = user_id

    def test_scenario_1_authenticated_user_command_executes(self):
        """Scenario 1: Registered user logs in. Same user gives command -> Command executes."""
        self._login_user(self.user_a_id, self.user_a_name)

        with open(self.voice_a_path, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'open compiler',
            'audio_file': (io.BytesIO(audio_bytes), 'voice_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        res_json = res.get_json()
        self.assertTrue(res_json.get('success'))
        self.assertTrue(res_json.get('authenticated'))
        self.assertGreaterEqual(res_json.get('similarity_score', 0), getattr(Config, 'VOICE_MATCH_THRESHOLD', 0.68))
        self.assertEqual(res_json.get('category'), 'Compiler')

    def test_scenario_2_unknown_person_voice_rejected(self):
        """Scenario 2: Registered user logs in. Another person's voice gives command -> Command rejected (401)."""
        self._login_user(self.user_a_id, self.user_a_name)

        with open(self.intruder_voice_path, 'rb') as f:
            intruder_bytes = f.read()

        data = {
            'command': 'run code',
            'audio_file': (io.BytesIO(intruder_bytes), 'intruder_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401)
        res_json = res.get_json()
        self.assertFalse(res_json.get('success'))
        self.assertTrue(res_json.get('unauthorized'))
        self.assertFalse(res_json.get('authenticated', True))
        self.assertIn("Unauthorized Speaker Detected", res_json.get('message', ''))

    def test_scenario_3_cross_user_voice_rejected(self):
        """Scenario 3: Different registered user (User B) speaks while User A is logged in -> Command rejected (401)."""
        # User A is logged in
        self._login_user(self.user_a_id, self.user_a_name)

        # But User B speaks
        with open(self.voice_b_path, 'rb') as f:
            user_b_bytes = f.read()

        data = {
            'command': 'next slide',
            'audio_file': (io.BytesIO(user_b_bytes), 'bob_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401)
        res_json = res.get_json()
        self.assertFalse(res_json.get('success'))
        self.assertTrue(res_json.get('unauthorized'))
        self.assertIn("Unauthorized Speaker Detected", res_json.get('message', ''))

    def test_scenario_4_logged_out_voice_command_redirects_to_login(self):
        """Scenario 4: User logs out. Voice command given -> HTTP 401 with redirect to /login."""
        # Ensure session is empty / logged out
        with self.client.session_transaction() as sess:
            sess.clear()

        with open(self.voice_a_path, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'clear whiteboard',
            'audio_file': (io.BytesIO(audio_bytes), 'voice_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401)
        res_json = res.get_json()
        self.assertTrue(res_json.get('unauthorized'))
        self.assertIn('/login', res_json.get('redirect', ''))

    def test_scenario_5_relogin_voice_commands_execute_normally(self):
        """Scenario 5: User logs in again. Voice matches -> Commands execute normally."""
        # Log in again
        self._login_user(self.user_a_id, self.user_a_name)

        with open(self.voice_a_path, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'open whiteboard',
            'audio_file': (io.BytesIO(audio_bytes), 'voice_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        res_json = res.get_json()
        self.assertTrue(res_json.get('success'))
        self.assertTrue(res_json.get('authenticated'))
        self.assertEqual(res_json.get('category'), 'Whiteboard')

    def test_scenario_6_missing_audio_rejected_with_401(self):
        """Scenario 6: Live command without audio file is rejected with 401 Unauthorized."""
        self._login_user(self.user_a_id, self.user_a_name)

        # Call with only text JSON, no audio
        res = self.client.post('/voice/process_command', json={'command': 'run code'})
        self.assertEqual(res.status_code, 401)
        res_json = res.get_json()
        self.assertTrue(res_json.get('unauthorized'))
        self.assertIn("Audio sample required", res_json.get('message', ''))

if __name__ == '__main__':
    unittest.main()
