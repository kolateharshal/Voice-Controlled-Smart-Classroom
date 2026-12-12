import os
import sys
import unittest
import numpy as np
import wave
import struct
import tempfile
import time

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import Config
from backend.database import create_tables, create_user, get_user_by_id, delete_user
from backend.speech_auth import (
    preprocess_audio, extract_mfcc, generate_embedding, calculate_similarity,
    enroll_voice, verify_speaker, verify_speaker_audio, cache_speaker_embedding,
    get_cached_speaker_embedding, load_embedding
)
from backend.speech_command import process_voice_command

class TestVoiceSecurityAuth(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        create_tables()
        cls.test_username = f"testvoice_{int(time.time())}"
        cls.test_email = f"testvoice_{int(time.time())}@example.com"
        cls.user_id = create_user(
            full_name="Voice Test User",
            username=cls.test_username,
            email=cls.test_email,
            password_hash="scrypt:32768:8:1$dummy$hash"
        )
        cls.temp_dir = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        try:
            delete_user(cls.user_id)
        except Exception:
            pass

    def _create_dummy_wav(self, filename, freq=440.0, duration=2.0, sr=16000):
        filepath = os.path.join(self.temp_dir, filename)
        t = np.linspace(0, duration, int(sr * duration), False)
        # Generate sine wave sample
        sig = 0.5 * np.sin(2 * np.pi * freq * t)
        sig_int16 = (sig * 32767).astype(np.int16)

        with wave.open(filepath, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(sig_int16.tobytes())
        return filepath

    def test_01_three_sample_voice_enrollment(self):
        """Test 3-sample guided voice enrollment and embedding fusion."""
        s1 = self._create_dummy_wav("sample_1.wav", freq=440.0)
        s2 = self._create_dummy_wav("sample_2.wav", freq=445.0)
        s3 = self._create_dummy_wav("sample_3.wav", freq=450.0)

        res = enroll_voice(self.user_id, [s1, s2, s3])
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["sample_count"], 3)
        self.assertTrue(os.path.exists(res["embedding_path"]))

        # Verify RAM caching
        cached_emb = get_cached_speaker_embedding(self.user_id)
        self.assertIsNotNone(cached_emb)
        self.assertGreater(len(cached_emb), 0)

    def test_02_speaker_verification_authenticated_pass(self):
        """Test speaker verification for matching voice sample (PASS)."""
        matching_audio = self._create_dummy_wav("match.wav", freq=442.0)
        ver_res = verify_speaker(self.user_id, matching_audio, threshold=0.60)
        self.assertTrue(ver_res["authenticated"])
        self.assertGreaterEqual(ver_res["similarity_score"], 0.60)

    def test_03_stage1_command_speaker_authorization(self):
        """Test Stage-1 speaker authorization before executing commands."""
        matching_audio = self._create_dummy_wav("cmd_match.wav", freq=442.0)
        
        # Test command execution with matching voice sample
        exec_res = process_voice_command(
            user_id=self.user_id,
            raw_input_text="open dashboard",
            audio_sample=matching_audio
        )
        self.assertTrue(exec_res.get("success"))
        self.assertEqual(exec_res.get("category"), "Dashboard")

    def test_04_background_speaker_rejection(self):
        """Test command rejection when different/background voice sample is passed."""
        diff_path = os.path.join(self.temp_dir, "background_speaker.wav")
        np.random.seed(42)
        noise_samples = (np.random.uniform(-0.5, 0.5, 32000) * 32767).astype(np.int16)
        with wave.open(diff_path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(noise_samples.tobytes())

        # Cache reference embedding
        ref_audio = self._create_dummy_wav("ref_speaker.wav", freq=200.0)
        ref_emb = generate_embedding(ref_audio)
        cache_speaker_embedding(self.user_id, ref_emb)

        is_matched, score, thresh = verify_speaker_audio(self.user_id, diff_path, threshold=0.75)
        self.assertFalse(is_matched)

        # Test process_voice_command rejects non-matching voice when threshold is checked
        rej_res = process_voice_command(
            user_id=self.user_id,
            raw_input_text="run code",
            audio_sample=diff_path,
            threshold=0.75
        )
        self.assertFalse(rej_res.get("success"))
        self.assertTrue(rej_res.get("ignored"))
        self.assertIn("Voice authentication failed", rej_res.get("message"))

if __name__ == '__main__':
    unittest.main()
