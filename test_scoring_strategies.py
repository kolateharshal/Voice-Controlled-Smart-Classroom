import os
import sys
import numpy as np
import scipy.signal as signal
import torch

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from config import Config
from backend.speech_auth import (
    _init_speechbrain,
    read_wav_file,
    generate_embedding
)
from diagnose_pitch_variance import pitch_shift, time_stretch

def evaluate_scoring():
    sb = _init_speechbrain()
    y_base, sr = read_wav_file('voice/user_1/sample_1.wav')

    # Simulate 5 natural enrollment samples with slight natural variety:
    enroll_samples = [
        y_base,                                     # 1: Normal
        time_stretch(y_base, 1.1),                  # 2: Command/Crisp pace
        pitch_shift(y_base, sr, +1.5),              # 3: Slightly higher pitch/questioning
        pitch_shift(y_base, sr, -1.5),              # 4: Slightly lower pitch/calm
        y_base * 1.3                                # 5: Confident/louder
    ]
    enroll_embs = [generate_embedding(s) for s in enroll_samples]
    centroid = np.mean(enroll_embs, axis=0)
    centroid = centroid / np.linalg.norm(centroid)

    # Now test genuine variations and impostors
    test_cases = {
        'Genuine Normal': y_base,
        'Genuine Higher Pitch (+3st)': pitch_shift(y_base, sr, +3),
        'Genuine Lower Pitch (-3st)': pitch_shift(y_base, sr, -3),
        'Genuine Faster (1.25x)': time_stretch(y_base, 1.25),
        'Genuine Slower (0.8x)': time_stretch(y_base, 0.8),
        'Genuine Loud (2.0x)': y_base * 2.0,
        'Genuine Quiet (0.3x)': y_base * 0.3,
        'Genuine Short (0.8s) + High Pitch (+2st)': pitch_shift(y_base[int(sr*1):int(sr*1.8)], sr, +2),
        'Impostor (diff_sample.wav)': read_wav_file('voice/diff_sample.wav')[0]
    }

    print(f"{'Case':<42} | {'Centroid':<10} | {'Max':<10} | {'Top-2 Avg':<10} | {'Ensemble':<10}")
    print('-' * 95)
    for name, audio in test_cases.items():
        emb = generate_embedding(audio)
        s_c = float(np.dot(centroid, emb))
        sims = [float(np.dot(s, emb)) for s in enroll_embs]
        s_max = max(sims)
        sims_sorted = sorted(sims, reverse=True)
        s_top2 = float(np.mean(sims_sorted[:2]))
        # Balanced ensemble: 40% centroid, 40% top-2 avg, 20% max
        s_ensemble = 0.40 * s_c + 0.40 * s_top2 + 0.20 * s_max
        print(f"{name:<42} | {s_c:.4f}     | {s_max:.4f}     | {s_top2:.4f}     | {s_ensemble:.4f}")

if __name__ == '__main__':
    evaluate_scoring()
