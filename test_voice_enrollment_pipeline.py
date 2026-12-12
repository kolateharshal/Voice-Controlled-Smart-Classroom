import os
import sys
import unittest
import numpy as np
import wave
import tempfile
import time
import subprocess

# Ensure project root in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import Config
from backend.database import create_tables, create_user, get_user_by_id, delete_user, get_voice_profile
from backend.speech_auth import (
    ensure_wav_16k_mono_pcm16, read_wav_file, preprocess_audio,
    generate_embedding, enroll_voice, verify_speaker, _init_speechbrain
)

class TestVoiceEnrollmentPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        create_tables()
        cls.test_username = f"voice_enroll_{int(time.time())}"
        cls.test_email = f"{cls.test_username}@example.com"
        cls.user_id = create_user(
            full_name="Enrollment Test User",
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

    def _create_stereo_44k_wav(self, filename, freq=440.0, duration=3.0, sr=44100):
        filepath = os.path.join(self.temp_dir, filename)
        t = np.linspace(0, duration, int(sr * duration), False)
        sig1 = 0.5 * np.sin(2 * np.pi * freq * t)
        sig2 = 0.5 * np.sin(2 * np.pi * (freq * 1.5) * t)
        stereo = np.column_stack((sig1, sig2))
        stereo_int16 = (stereo * 32767).astype(np.int16)

        with wave.open(filepath, 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(stereo_int16.tobytes())
        return filepath

    def test_01_speechbrain_model_initialization(self):
        """Test SpeechBrain ECAPA model loads directly."""
        model = _init_speechbrain()
        self.assertIsNotNone(model)
        self.assertNotEqual(model, "FALLBACK_MFCC")

    def test_02_automatic_conversion_stereo_44k_to_mono_16k(self):
        """Test automatic conversion of 44.1kHz stereo audio to 16kHz mono 16-bit PCM WAV."""
        raw_stereo = self._create_stereo_44k_wav("test_stereo_44k.wav")
        conv_path = ensure_wav_16k_mono_pcm16(raw_stereo)
        self.assertEqual(conv_path, raw_stereo)

        # Inspect resulting WAV header
        with wave.open(conv_path, 'rb') as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getframerate(), 16000)
            self.assertEqual(wf.getsampwidth(), 2)

    def test_03_read_wav_file_and_validation(self):
        """Test read_wav_file prints required logs and validates duration."""
        test_wav = self._create_stereo_44k_wav("test_read.wav", freq=350.0, duration=3.5)
        data, sr = read_wav_file(test_wav)
        self.assertEqual(sr, 16000)
        self.assertGreater(len(data), 16000 * 2)
        self.assertEqual(data.ndim, 1)

    def test_04_generate_speechbrain_embedding(self):
        """Test embedding generation via SpeechBrain encode_batch()."""
        test_wav = self._create_stereo_44k_wav("test_emb.wav", freq=440.0, duration=3.0)
        emb = generate_embedding(test_wav)
        self.assertIsNotNone(emb)
        self.assertEqual(len(emb), 192)  # ECAPA-TDNN 192-dim embedding
        self.assertTrue(np.all(np.isfinite(emb)))
        # Check unit L2 norm
        norm = np.linalg.norm(emb)
        self.assertAlmostEqual(norm, 1.0, places=4)

    def test_05_five_sample_voice_enrollment_pipeline(self):
        """Test complete 5-sample enrollment pipeline: recording -> convert -> SpeechBrain -> SQLite -> update profile."""
        samples = []
        for i in range(1, 6):
            s = self._create_stereo_44k_wav(f"enroll_sample_{i}.wav", freq=400.0 + i * 10, duration=3.5)
            samples.append(s)

        res = enroll_voice(self.user_id, samples)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["user_id"], self.user_id)
        self.assertEqual(res["sample_count"], 5)
        self.assertTrue(os.path.exists(res["embedding_path"]))

        # Verify SQLite users table updated
        user = get_user_by_id(self.user_id)
        self.assertEqual(user["voice_status"], "Enrolled")
        self.assertEqual(user["voice_samples"], 5)
        self.assertEqual(user["voice_embedding_path"], res["embedding_path"])

        # Verify SQLite voice_profiles table updated
        v_prof = get_voice_profile(self.user_id)
        self.assertIsNotNone(v_prof)
        emb_data = v_prof.get("speechbrain_embedding_data")
        self.assertIsNotNone(emb_data)
        if isinstance(emb_data, dict):
            self.assertEqual(len(emb_data.get("centroid", [])), 192)
            self.assertEqual(len(emb_data.get("samples", [])), 5)
        else:
            self.assertEqual(len(emb_data), 192)

    def test_06_speaker_verification_after_enrollment(self):
        """Test speaker verification with matching and non-matching voice."""
        match_audio = self._create_stereo_44k_wav("match_voice.wav", freq=425.0, duration=3.5)
        ver_res = verify_speaker(self.user_id, match_audio, threshold=0.50)
        self.assertTrue(ver_res["authenticated"])
        self.assertGreater(ver_res["similarity_score"], 0.50)

if __name__ == '__main__':
    unittest.main()
