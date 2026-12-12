import os
import sys
import wave
import numpy as np
import scipy.signal as signal
import torch

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from config import Config
from backend.speech_auth import (
    _init_speechbrain,
    read_wav_file,
    preprocess_audio,
    generate_embedding,
    enroll_voice,
    load_embedding,
    calculate_similarity
)

def pitch_shift(y, sr, semitones):
    """Pitch shift audio by semitones using resampling method."""
    factor = 2.0 ** (semitones / 12.0)
    # Resample to change pitch + duration
    new_len = int(len(y) / factor)
    resampled = signal.resample(y, new_len)
    # Time stretch back to original length using linear interpolation
    x_old = np.linspace(0, 1, len(resampled))
    x_new = np.linspace(0, 1, len(y))
    return np.interp(x_new, x_old, resampled).astype(np.float32)

def time_stretch(y, rate):
    """Change speaking rate (speed up or slow down) without changing pitch."""
    # rate > 1.0 means faster, rate < 1.0 means slower
    new_len = int(len(y) / rate)
    indices = np.round(np.linspace(0, len(y) - 1, new_len)).astype(int)
    return y[indices].astype(np.float32)

def run_diagnostics():
    sb = _init_speechbrain()
    enroll_paths = [f'voice/user_1/sample_{i}.wav' for i in range(1, 6)]
    
    # 1. Enroll user 999 as test user
    from backend.database import connect_database
    conn = connect_database()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (id, username, email, full_name, password_hash) VALUES (999, 'diag_user', 'diag@test.com', 'Diag User', 'hash')")
    conn.commit()
    conn.close()

    enroll_res = enroll_voice(999, enroll_paths)
    print("Enrollment result:", enroll_res['status'])
    profile = load_embedding(999)
    centroid = np.array(profile, dtype=np.float32).flatten()
    samples = getattr(profile, 'samples', [])
    print(f"Centroid norm: {np.linalg.norm(centroid):.4f}, Enrolled samples: {len(samples)}")

    # Base audio
    y_base, sr = read_wav_file('voice/user_1/sample_1.wav')

    # Test conditions
    tests = {
        "Normal Voice (Sample 1)": y_base,
        "Normal Voice (Sample 2)": read_wav_file('voice/user_1/sample_2.wav')[0],
        "Higher Pitch (+2 semitones)": pitch_shift(y_base, sr, +2),
        "Higher Pitch (+4 semitones)": pitch_shift(y_base, sr, +4),
        "Lower Pitch (-2 semitones)": pitch_shift(y_base, sr, -2),
        "Lower Pitch (-4 semitones)": pitch_shift(y_base, sr, -4),
        "Faster Speech (1.25x speed)": time_stretch(y_base, 1.25),
        "Slower Speech (0.80x speed)": time_stretch(y_base, 0.80),
        "Quiet Speech (0.25x amplitude)": y_base * 0.25,
        "Loud Speech (2.5x amplitude)": y_base * 2.5,
        "Short Command (0.8s cutout)": y_base[int(sr*1.0):int(sr*1.8)],
        "Short Command (1.5s cutout)": y_base[int(sr*1.0):int(sr*2.5)],
        "Impostor / Different Speaker": read_wav_file('voice/diff_sample.wav')[0]
    }

    print("\n" + "=" * 80)
    print(f"{'Condition':<32} | {'Centroid Sim':<12} | {'Max Sample Sim':<14} | {'Top-3 Avg':<10}")
    print("=" * 80)

    for name, audio in tests.items():
        emb = generate_embedding(audio)
        emb_norm = np.linalg.norm(emb)
        sim_centroid = float(np.dot(centroid, emb) / (np.linalg.norm(centroid) * emb_norm)) if emb_norm > 0 else 0
        
        sample_sims = []
        for s in samples:
            s_arr = np.array(s, dtype=np.float32).flatten()
            s_norm = np.linalg.norm(s_arr)
            sim_s = float(np.dot(s_arr, emb) / (s_norm * emb_norm)) if (s_norm > 0 and emb_norm > 0) else 0
            sample_sims.append(sim_s)
        
        max_sample_sim = max(sample_sims) if sample_sims else sim_centroid
        sample_sims_sorted = sorted(sample_sims, reverse=True)
        top3_avg = float(np.mean(sample_sims_sorted[:3])) if len(sample_sims_sorted) >= 3 else max_sample_sim

        print(f"{name:<32} | {sim_centroid:.4f}       | {max_sample_sim:.4f}         | {top3_avg:.4f}")

    print("=" * 80)

if __name__ == '__main__':
    run_diagnostics()
