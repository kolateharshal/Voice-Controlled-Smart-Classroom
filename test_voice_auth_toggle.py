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
from backend.database import create_user
from backend.speech_auth import enroll_voice

class TestVoiceAuthToggle(unittest.TestCase):
    """
    Automated Unit & Integration Tests for Toggleable Voice Authentication Mode:
    - Mode 1: Voice Authentication OFF (Default) -> Any user command executes.
    - Toggle endpoint /voice/toggle_auth_mode -> GET / POST toggles session state.
    - Mode 2: Voice Authentication ON -> Requires speaker verification.
    - Borderline match retry mechanism -> Asks user once 'Please repeat your command.'
    - Unauthorized speaker rejected with 401 when Mode 2 is ON.
    """

    @classmethod
    def setUpClass(cls):
        import uuid
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.temp_dir = tempfile.mkdtemp()

        uid_suffix = uuid.uuid4().hex[:8]
        # Registered User (Alice)
        cls.user_name = f"alice_{uid_suffix}"
        cls.user_email = f"alice_{uid_suffix}@classroom.edu"
        from werkzeug.security import generate_password_hash
        pwd_hash = generate_password_hash("TestPassword123!")
        cls.user_id = create_user("Alice Smith", cls.user_name, cls.user_email, pwd_hash)

        # Enrolled voice samples for Alice (180Hz)
        samples = [
            cls._create_distinct_wav(cls.temp_dir, f"sample_{i}.wav", base_freq=180.0 + i * 2.0, harmonics=[360.0, 540.0])
            for i in range(3)
        ]
        enroll_voice(cls.user_id, samples)

        # Same user command audio (Alice)
        cls.alice_cmd_wav = cls._create_distinct_wav(cls.temp_dir, "alice_cmd.wav", base_freq=182.0, harmonics=[360.0, 540.0])
        # Different speaker command audio (Intruder 800Hz)
        cls.intruder_cmd_wav = cls._create_distinct_wav(cls.temp_dir, "intruder_cmd.wav", base_freq=800.0, harmonics=[1600.0, 2400.0])

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def setUp(self):
        self.client = self.app.test_client()

    @classmethod
    def _create_distinct_wav(cls, temp_dir, filename, base_freq=220.0, harmonics=None, duration=2.5, sr=16000):
        harmonics = harmonics or []
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        audio = 0.5 * np.sin(2 * np.pi * base_freq * t)
        for h in harmonics:
            audio += 0.25 * np.sin(2 * np.pi * h * t)
        audio = (audio / np.max(np.abs(audio))) * 32767
        audio_int16 = audio.astype(np.int16)

        path = os.path.join(temp_dir, filename)
        with wave.open(path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(audio_int16.tobytes())
        return path

    def _login(self, voice_auth_enabled=False):
        with self.client.session_transaction() as sess:
            sess['user_id'] = self.user_id
            sess['username'] = self.user_name
            sess['name'] = "Alice Smith"
            sess['email'] = self.user_email
            sess['voice_verified'] = True
            sess['voice_auth_enabled'] = voice_auth_enabled
            sess['voice_borderline_retry'] = 0
            sess['login_timestamp'] = time.time()

    def test_01_default_mode_is_off_and_executes_without_biometrics(self):
        """Mode 1 (Default: OFF) -> Any user command executes without speaker verification."""
        self._login(voice_auth_enabled=False)

        # Command with no audio file
        res = self.client.post('/voice/process_command', data={'command': 'open compiler'})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get('success'))
        self.assertTrue(data.get('authenticated'))
        self.assertFalse(data.get('voice_auth_enabled'))
        self.assertEqual(data.get('category'), 'Compiler')

    def test_02_mode_off_executes_even_with_other_voice(self):
        """Mode 1 (OFF) -> Even if different person's voice audio is sent, command executes."""
        self._login(voice_auth_enabled=False)

        with open(self.intruder_cmd_wav, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'next slide',
            'audio_file': (io.BytesIO(audio_bytes), 'cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        res_data = res.get_json()
        self.assertTrue(res_data.get('success'))
        self.assertTrue(res_data.get('authenticated'))
        self.assertFalse(res_data.get('voice_auth_enabled'))

    def test_03_toggle_auth_mode_endpoint(self):
        """Toggle endpoint /voice/toggle_auth_mode correctly updates session state."""
        self._login(voice_auth_enabled=False)

        # GET initial state
        res = self.client.get('/voice/toggle_auth_mode')
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.get_json().get('voice_auth_enabled'))
        self.assertEqual(res.get_json().get('state'), 'OFF')

        # POST enable: True
        res = self.client.post('/voice/toggle_auth_mode', json={'enabled': True})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json().get('voice_auth_enabled'))
        self.assertEqual(res.get_json().get('state'), 'ON')

        # GET updated state
        res = self.client.get('/voice/toggle_auth_mode')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json().get('voice_auth_enabled'))

        # POST enable: False
        res = self.client.post('/voice/toggle_auth_mode', json={'enabled': False})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.get_json().get('voice_auth_enabled'))
        self.assertEqual(res.get_json().get('state'), 'OFF')

    def test_04_mode_on_requires_audio(self):
        """Mode 2 (ON) -> Missing audio returns 401 Unauthorized."""
        self._login(voice_auth_enabled=True)

        res = self.client.post('/voice/process_command', data={'command': 'clear whiteboard'})
        self.assertEqual(res.status_code, 401)
        res_data = res.get_json()
        self.assertFalse(res_data.get('success'))
        self.assertTrue(res_data.get('unauthorized'))
        self.assertIn("Audio sample required", res_data.get('message', ''))

    def test_05_mode_on_authenticated_user_voice_executes(self):
        """Mode 2 (ON) -> Authenticated user's voice verifies with SpeechBrain and executes."""
        self._login(voice_auth_enabled=True)

        with open(self.alice_cmd_wav, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'open whiteboard',
            'audio_file': (io.BytesIO(audio_bytes), 'alice_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        res_data = res.get_json()
        self.assertTrue(res_data.get('success'))
        self.assertTrue(res_data.get('authenticated'))
        self.assertTrue(res_data.get('voice_auth_enabled'))
        self.assertGreaterEqual(res_data.get('similarity_score', 0), 0.70)
        self.assertEqual(res_data.get('category'), 'Whiteboard')

    def test_06_mode_on_unauthorized_voice_rejected(self):
        """Mode 2 (ON) -> Unauthorized person's voice returns 401 and rejects command."""
        self._login(voice_auth_enabled=True)

        with open(self.intruder_cmd_wav, 'rb') as f:
            audio_bytes = f.read()

        data = {
            'command': 'run code',
            'audio_file': (io.BytesIO(audio_bytes), 'intruder_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401)
        res_data = res.get_json()
        self.assertFalse(res_data.get('success'))
        self.assertTrue(res_data.get('unauthorized'))
        self.assertIn("Unauthorized Speaker Detected", res_data.get('message', ''))

    def test_07_logout_clears_session_and_toggle_state(self):
        """Logout clears the session and resets auth state."""
        self._login(voice_auth_enabled=True)

        res = self.client.get('/logout')
        self.assertEqual(res.status_code, 302)

        # After logout, accessing voice toggle API requires login (returns 401 with login redirect)
        res = self.client.get('/voice/toggle_auth_mode')
        self.assertEqual(res.status_code, 401)
        self.assertTrue(res.get_json().get('unauthorized'))

    def test_08_borderline_similarity_triggers_retry_prompt(self):
        """When voice similarity is near threshold, prompts user once to repeat command."""
        self._login(voice_auth_enabled=True)

        # Create a borderline audio with frequency slightly offset
        borderline_wav = self._create_distinct_wav(self.temp_dir, "borderline.wav", base_freq=180.0, harmonics=[360.0])

        with open(borderline_wav, 'rb') as f:
            audio_bytes = f.read()

        # Mock verify_speaker_audio to return a borderline score (e.g. threshold - 0.03)
        import backend.speech_auth
        orig_verify = backend.speech_auth.verify_speaker_audio
        try:
            cur_th = getattr(Config, 'VOICE_MATCH_THRESHOLD', 0.68)
            backend.speech_auth.verify_speaker_audio = lambda uid, path, threshold=None: (False, (threshold or cur_th) - 0.03, threshold or cur_th)

            data = {
                'command': 'open compiler',
                'audio_file': (io.BytesIO(audio_bytes), 'borderline.wav')
            }
            res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
            self.assertEqual(res.status_code, 200)
            res_json = res.get_json()
            self.assertTrue(res_json.get('retry'))
            self.assertTrue(res_json.get('borderline'))
            self.assertEqual(res_json.get('message'), 'Please repeat your command.')

            data2 = {
                'command': 'open compiler',
                'audio_file': (io.BytesIO(audio_bytes), 'borderline2.wav')
            }
            res2 = self.client.post('/voice/process_command', data=data2, content_type='multipart/form-data')
            self.assertEqual(res2.status_code, 401)
            res2_json = res2.get_json()
            self.assertTrue(res2_json.get('unauthorized'))
            self.assertIn("Unauthorized Speaker Detected", res2_json.get('message', ''))
        finally:
            backend.speech_auth.verify_speaker_audio = orig_verify

if __name__ == '__main__':
    unittest.main()
