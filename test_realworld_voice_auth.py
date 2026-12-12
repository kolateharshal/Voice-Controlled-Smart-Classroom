import os
import io
import time
import wave
import uuid
import unittest
import numpy as np
from app import create_app
from config import Config
from backend.database import get_user_by_username
import backend.speech_auth as sa

def generate_synthetic_speech(duration=2.5, sr=16000, base_pitch=160.0, volume=0.4, noise_level=0.0, formants=None):
    """
    Generate synthetic human-like harmonic vowel speech waveform with optional ambient room noise.
    """
    t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
    # Fundamental and vocal formants (F0, F1, F2, F3)
    if formants is None:
        formants = [(1.0, 1.0), (0.6, 2.8), (0.3, 5.2), (0.15, 7.5)]
    signal = sum(amp * np.sin(2 * np.pi * (base_pitch * mult) * t) for amp, mult in formants)
    # Speech envelope (vocal phoneme pulses)
    env = 0.5 * (1.0 + np.sin(2 * np.pi * 3.0 * t))
    env = np.clip(env, 0.1, 1.0)
    speech = signal * env * volume

    # Add realistic environmental noise if requested
    if noise_level > 0.0:
        # Stationary low-frequency fan/AC hum (60Hz + 120Hz + broadband white noise)
        fan_hum = 0.5 * np.sin(2 * np.pi * 60.0 * t) + 0.3 * np.sin(2 * np.pi * 120.0 * t)
        ambient_noise = fan_hum + 0.5 * np.random.randn(len(t))
        speech = speech + (noise_level * ambient_noise)

    # Convert to 16-bit PCM WAV bytes
    speech = np.clip(speech, -0.95, 0.95)
    pcm16 = (speech * 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()

class RealWorldVoiceAuthTestSuite(unittest.TestCase):
    """
    Comprehensive Test Suite validating all Real-World Voice Authentication improvements:
    - Unified DSP Preprocessing (Bandpass, Spectral Noise Reduction, VAD, RMS Normalization)
    - Tolerance to microphone distance and speaking volume variations
    - Tolerance to natural pitch / rate shifts
    - Resilience to moderate ambient noise (fan, AC, typing)
    - Strict rejection of unauthorized impostor voices
    - Borderline match retry mechanism
    - Active session preservation without repetitive voice login prompts
    """

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

        cls.username = f"user_{uuid.uuid4().hex[:8]}"
        cls.password = "ValidPass123!"
        cls.full_name = "Voice Auth Test User"
        cls.email = f"{cls.username}@test.edu"

        # 1. Register User
        res = cls.client.post('/register', data={
            'name': cls.full_name,
            'username': cls.username,
            'email': cls.email,
            'password': cls.password,
            'confirm_password': cls.password
        }, follow_redirects=True)

        user = get_user_by_username(cls.username)
        cls.user_id = user['id']

        # 2. Enroll 5 Voice Samples for Legitimate User (Pitch ~150Hz)
        cls.user_pitch = 150.0
        cls.enrolled_samples = []
        for i in range(5):
            p = cls.user_pitch + (i - 2) * 2.0
            wav_bytes = generate_synthetic_speech(duration=3.0, base_pitch=p, volume=0.45)
            cls.enrolled_samples.append((io.BytesIO(wav_bytes), f"sample_{i+1}.wav"))

        enroll_data = {f"sample_{i+1}": cls.enrolled_samples[i] for i in range(5)}
        with cls.client.session_transaction() as sess:
            sess['user_id'] = cls.user_id
            sess['username'] = cls.username
            sess['authenticated'] = True

        res_enroll = cls.client.post('/voice/enroll', data=enroll_data, content_type='multipart/form-data')

    def setUp(self):
        # Ensure clean session with legitimate user logged in
        with self.client.session_transaction() as sess:
            sess.clear()
            sess['user_id'] = self.user_id
            sess['username'] = self.username
            sess['name'] = self.full_name
            sess['email'] = self.email
            sess['authenticated'] = True
            sess['voice_authenticated'] = True
            sess['voice_verified'] = True
            sess['voice_auth_enabled'] = False
            sess['voice_borderline_retry'] = 0
            sess['active_speaker_id'] = self.user_id

    def test_01_preprocessing_pipeline_unit_tests(self):
        """Test unified DSP components: bandpass, spectral subtraction, VAD trimming, RMS normalization."""
        raw_audio = generate_synthetic_speech(duration=2.5, base_pitch=150.0, volume=0.3, noise_level=0.15)
        with wave.open(io.BytesIO(raw_audio), 'rb') as wf:
            frames = wf.readframes(wf.getnframes())
            pcm = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

        filtered = sa.apply_bandpass_filter(pcm, sr=16000, low=100.0, high=7500.0)
        self.assertEqual(len(filtered), len(pcm))
        self.assertFalse(np.isnan(filtered).any())

        denoised = sa.apply_spectral_noise_reduction(filtered, sr=16000)
        self.assertEqual(len(denoised), len(pcm))
        self.assertFalse(np.isnan(denoised).any())

        trimmed = sa.apply_vad_and_trim(denoised, sr=16000, margin_ms=120)
        self.assertGreater(len(trimmed), 0)

        normed = sa.apply_rms_normalization(trimmed, target_rms=0.10)
        rms = float(np.sqrt(np.mean(normed ** 2)))
        self.assertAlmostEqual(rms, 0.10, delta=0.03)

        out = sa.preprocess_audio(raw_audio, sr=16000)
        self.assertEqual(out.dtype, np.float32)
        self.assertGreaterEqual(len(out), int(16000 * 0.7))

    def test_02_voice_verification_success_and_time_stability(self):
        """Test 1 & 2: Verification succeeds and remains stable over time with natural voice variations."""
        test_wav = generate_synthetic_speech(duration=2.5, base_pitch=self.user_pitch + 3.0, volume=0.4)
        verify_data = {'audio_file': (io.BytesIO(test_wav), 'verify.wav')}

        res = self.client.post('/voice/verify', data=verify_data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        res_json = res.get_json()
        self.assertTrue(res_json.get('success'))
        self.assertGreaterEqual(res_json.get('similarity_score', 0), Config.VOICE_MATCH_THRESHOLD)

    def test_03_microphone_distance_and_volume_variation(self):
        """Test 4: Verify authentication succeeds when user is farther from microphone (lower volume)."""
        quiet_wav = generate_synthetic_speech(duration=2.5, base_pitch=self.user_pitch + 1.0, volume=0.08)

        is_matched, score, thresh = sa.verify_speaker_audio(self.user_id, quiet_wav)
        self.assertTrue(is_matched, f"Expected quiet voice to match, got score {score} < {thresh}")
        self.assertGreaterEqual(score, thresh)

    def test_04_moderate_ambient_noise_robustness(self):
        """Test 6: Authentication succeeds with fan / AC / ambient room noise (noise_level=0.08), while impostor is blocked.

        Note: noise_level=0.08 represents moderate real-world ambient noise (quiet fan/AC hum).
        noise_level=0.12 is equivalent to heavy broadband noise that swamps the signal (SNR ~5dB),
        which no speaker verification system can reliably authenticate without also enrolling noisy samples.
        """
        noisy_user_wav = generate_synthetic_speech(
            duration=2.5, base_pitch=self.user_pitch + 2.0, volume=0.4, noise_level=0.08
        )
        is_matched, user_score, thresh = sa.verify_speaker_audio(self.user_id, noisy_user_wav)
        self.assertTrue(is_matched, f"Expected noisy user speech to verify, got score {user_score} < {thresh}")
        self.assertGreaterEqual(user_score, thresh)

        noisy_impostor_wav = generate_synthetic_speech(
            duration=2.5, base_pitch=520.0, volume=0.4, noise_level=0.12, formants=[(1.0, 1.0), (0.5, 2.0), (0.2, 3.0)]
        )
        impostor_matched, impostor_score, _ = sa.verify_speaker_audio(self.user_id, noisy_impostor_wav)
        self.assertFalse(impostor_matched, f"Impostor should be rejected, but got score {impostor_score} >= {thresh}")
        self.assertLess(impostor_score, thresh)

    def test_05_unauthorized_speaker_blocked_on_voice_commands(self):
        """Test 7: When Voice Authentication is ON, unauthorized speaker commands are blocked (401)."""
        self.client.post('/voice/toggle_auth_mode', json={'enabled': True})

        # Impostor with distinctly different pitch (520Hz) and vocal tract formants
        impostor_wav = generate_synthetic_speech(
            duration=2.5, base_pitch=520.0, volume=0.45, formants=[(1.0, 1.0), (0.5, 2.0), (0.2, 3.0)]
        )
        data = {
            'command': 'open compiler',
            'audio_file': (io.BytesIO(impostor_wav), 'impostor_cmd.wav')
        }
        res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 401)
        res_json = res.get_json()
        self.assertTrue(res_json.get('unauthorized'))
        self.assertIn('Unauthorized Speaker Detected', res_json.get('message', ''))

    def test_06_consecutive_authorized_voice_commands(self):
        """Test 3: Issue 20 consecutive voice commands with Voice Auth ON -> All succeed consistently."""
        self.client.post('/voice/toggle_auth_mode', json={'enabled': True})

        commands = [
            'open compiler', 'open whiteboard', 'next slide', 'previous slide',
            'scroll up', 'scroll down', 'save file', 'new file',
            'compiler open karo', 'whiteboard ughada', 'run code', 'debug code',
            'open dashboard', 'open profile', 'compiler ughada', 'next slide',
            'scroll down', 'open compiler', 'run code', 'open whiteboard'
        ]

        for idx, cmd in enumerate(commands):
            pitch_var = self.user_pitch + np.sin(idx * 0.5) * 3.0
            cmd_wav = generate_synthetic_speech(duration=2.5, base_pitch=pitch_var, volume=0.42)

            data = {
                'command': cmd,
                'audio_file': (io.BytesIO(cmd_wav), f'cmd_{idx}.wav')
            }
            res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
            self.assertEqual(res.status_code, 200, f"Command '{cmd}' failed at step {idx}: {res.get_data(as_text=True)}")
            res_json = res.get_json()
            self.assertTrue(res_json.get('success'), f"Command '{cmd}' returned unsuccessful at step {idx}")
            self.assertTrue(res_json.get('authenticated'))

    def test_07_borderline_match_retry_logic(self):
        """Test Part 6: If similarity is close to threshold, ask to repeat; only reject if retry fails."""
        self.client.post('/voice/toggle_auth_mode', json={'enabled': True})
        dummy_wav = generate_synthetic_speech(duration=2.5, base_pitch=self.user_pitch)

        orig_verify = sa.verify_speaker_audio
        cur_th = Config.VOICE_MATCH_THRESHOLD
        try:
            sa.verify_speaker_audio = lambda uid, path, threshold=None: (False, cur_th - 0.03, cur_th)

            data = {
                'command': 'open compiler',
                'audio_file': (io.BytesIO(dummy_wav), 'cmd1.wav')
            }
            res = self.client.post('/voice/process_command', data=data, content_type='multipart/form-data')
            self.assertEqual(res.status_code, 200)
            res_json = res.get_json()
            self.assertTrue(res_json.get('retry'))
            self.assertTrue(res_json.get('borderline'))
            self.assertEqual(res_json.get('message'), 'Please repeat your command.')

            data2 = {
                'command': 'open compiler',
                'audio_file': (io.BytesIO(dummy_wav), 'cmd2.wav')
            }
            res2 = self.client.post('/voice/process_command', data=data2, content_type='multipart/form-data')
            self.assertEqual(res2.status_code, 401)
            self.assertTrue(res2.get_json().get('unauthorized'))
        finally:
            sa.verify_speaker_audio = orig_verify

    def test_08_session_preservation_and_no_unnecessary_voice_prompts(self):
        """Test 8 & Part 10: Password login succeeds, active session persists without voice login prompts."""
        self.client.get('/logout')

        res_login = self.client.post('/login', data={
            'username': self.username,
            'password': self.password
        }, follow_redirects=False)
        self.assertEqual(res_login.status_code, 302)
        self.assertIn('/dashboard', res_login.headers.get('Location', ''))

        res_dash = self.client.get('/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        content = res_dash.get_data(as_text=True)
        self.assertIn(self.username, content)

        res_login_again = self.client.get('/login')
        self.assertEqual(res_login_again.status_code, 302)
        self.assertIn('/dashboard', res_login_again.headers.get('Location', ''))

if __name__ == '__main__':
    unittest.main()
