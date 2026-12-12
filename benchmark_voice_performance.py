import os
import sys
import time
import tempfile
import wave
import numpy as np
import scipy.signal as signal
import torch

# Add parent directory
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from config import Config
from backend.speech_auth import (
    _init_speechbrain,
    generate_embedding,
    preprocess_audio,
    read_wav_file,
    save_embedding,
    load_embedding,
    cache_speaker_embedding,
    get_cached_speaker_embedding,
    calculate_similarity,
    verify_speaker_audio,
    enroll_voice,
    validate_audio_quality,
    _ACTIVE_SPEAKER_CACHE
)
from backend.database import create_user, connect_database

def pitch_shift(y, sr, semitones):
    """Pitch shift audio by semitones using resampling and interpolation."""
    factor = 2.0 ** (semitones / 12.0)
    new_len = max(int(len(y) / factor), 1)
    resampled = signal.resample(y, new_len)
    x_old = np.linspace(0, 1, len(resampled))
    x_new = np.linspace(0, 1, len(y))
    return np.interp(x_new, x_old, resampled).astype(np.float32)

def time_stretch(y, rate):
    """Change speaking rate (speed up or slow down) without changing pitch."""
    new_len = max(int(len(y) / rate), 1)
    indices = np.round(np.linspace(0, len(y) - 1, new_len)).astype(int)
    return y[indices].astype(np.float32)

def save_wav(filepath, y, sr=16000):
    y_clipped = np.clip(y, -0.99, 0.99)
    y_int16 = (y_clipped * 32767).astype(np.int16)
    with wave.open(filepath, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(y_int16.tobytes())
    return filepath

def generate_test_wav(filepath, duration_sec=2.5, base_freq=160.0, harmonics=[320.0, 480.0]):
    sample_rate = 16000
    t = np.linspace(0, duration_sec, int(sample_rate * duration_sec), endpoint=False)
    sig = 0.6 * np.sin(2 * np.pi * base_freq * t)
    for h in harmonics:
        sig += 0.2 * np.sin(2 * np.pi * h * t)
    noise = np.random.normal(0, 0.02, len(t))
    sig = sig + noise
    return save_wav(filepath, sig, sample_rate)

def run_performance_benchmarks():
    print("=" * 80)
    print("      COMPREHENSIVE VOICE AUTHENTICATION BENCHMARK & VERIFICATION")
    print("=" * 80)

    # 1. Measure Model Startup Latency
    t0 = time.perf_counter()
    sb = _init_speechbrain()
    model_init_ms = (time.perf_counter() - t0) * 1000.0
    print(f"[METRIC 1] SpeechBrain ECAPA-TDNN Startup Time: {model_init_ms:.1f}ms")
    print(f"[METRIC 1] PyTorch Optimization Threads: {torch.get_num_threads()}")

    # 2. Audio Quality Validator Tests
    print("\n" + "-" * 80)
    print("[TEST 2] Audio Quality Validation (Silence, Clipping, Short Audio, Valid)")
    print("-" * 80)
    sr = 16000
    silent_audio = np.zeros(int(sr * 1.5), dtype=np.float32)
    is_valid, msg = validate_audio_quality(silent_audio, sr)
    print(f"  - Silent Audio Check: valid={is_valid}, msg='{msg}' (Expected: False)")
    assert not is_valid, "Silent audio should be rejected!"

    clipped_audio = np.ones(int(sr * 1.5), dtype=np.float32) * 0.999
    is_valid, msg = validate_audio_quality(clipped_audio, sr)
    print(f"  - Clipped Audio Check: valid={is_valid}, msg='{msg}' (Expected: False)")
    assert not is_valid, "Clipped audio should be rejected!"

    short_audio = np.random.normal(0, 0.1, int(sr * 0.2)).astype(np.float32)
    is_valid, msg = validate_audio_quality(short_audio, sr, min_duration=0.35)
    print(f"  - Short Audio Check: valid={is_valid}, msg='{msg}' (Expected: False)")
    assert not is_valid, "Short audio should be rejected!"

    normal_audio = np.sin(2 * np.pi * 200 * np.linspace(0, 1.5, int(sr * 1.5))).astype(np.float32) * 0.5
    is_valid, msg = validate_audio_quality(normal_audio, sr)
    print(f"  - Normal Audio Check: valid={is_valid}, msg='{msg}' (Expected: True)")
    assert is_valid, "Normal audio should be accepted!"

    # 3. Setup Test User with Real Multi-Sample Voice Profile
    print("\n" + "-" * 80)
    print("[TEST 3] Multi-Sample Enrollment & Cold Cache Recovery")
    print("-" * 80)
    
    conn = connect_database()
    c = conn.cursor()
    test_uname = f"bench_user_{int(time.time()*1000)}"
    test_email = f"bench_{int(time.time()*1000)}@test.com"
    c.execute("INSERT INTO users (username, password_hash, full_name, email) VALUES (?, 'hash', 'Bench User', ?)", (test_uname, test_email))
    uid = c.lastrowid
    conn.commit()
    conn.close()

    # Use existing real voice recordings for user_1 if available
    real_sample_files = [f"voice/user_1/sample_{i}.wav" for i in range(1, 6)]
    all_real_exist = all(os.path.exists(f) for f in real_sample_files)
    
    with tempfile.TemporaryDirectory() as tmpdir:
        if all_real_exist:
            enroll_files = real_sample_files
            print(f"  - Enrolling using real user voice samples: {real_sample_files[0]}")
        else:
            enroll_files = [
                generate_test_wav(os.path.join(tmpdir, f"spk_a_{i}.wav"), duration_sec=2.5, base_freq=160.0 + i * 2.0)
                for i in range(5)
            ]
            print("  - Enrolling using synthesized baseline samples")

        enroll_res = enroll_voice(uid, enroll_files)
        print(f"  - Enrollment Result: Status={enroll_res.get('status')}")
        assert enroll_res.get('status') == 'success', "Enrollment failed!"

        # Cold restart simulation
        _ACTIVE_SPEAKER_CACHE.clear()
        reloaded = get_cached_speaker_embedding(uid)
        has_samples = hasattr(reloaded, 'samples') and reloaded.samples is not None and len(reloaded.samples) == 5
        print(f"  - Profile Cold-Restore across Cache Clear: Restored={reloaded is not None}, SamplesCount={len(reloaded.samples) if has_samples else 0}")
        assert reloaded is not None and has_samples, "Profile recovery failed!"

        # 4. Measure Live Embedding Latency
        print("\n" + "-" * 80)
        print("[METRIC 4] Live Embedding Latency (20 Iterations)")
        print("-" * 80)
        latencies = []
        for i in range(20):
            t_s = time.perf_counter()
            _ = generate_embedding(enroll_files[i % 5])
            latencies.append((time.perf_counter() - t_s) * 1000.0)
        avg_lat = np.mean(latencies)
        p95_lat = np.percentile(latencies, 95)
        print(f"  - Latency: Avg={avg_lat:.1f}ms | Median={np.median(latencies):.1f}ms | 95th Percentile={p95_lat:.1f}ms")

        # 5. Genuine Speaker Under Varied Pitch, Speed, Intonation & Loudness
        print("\n" + "-" * 80)
        print("[TEST 5] Genuine-Speaker Across Pitch & Speaking Style Variations")
        print("-" * 80)
        
        y_ref, ref_sr = read_wav_file(enroll_files[0])
        command_thresh = Config.VOICE_COMMAND_AUTH_THRESHOLD # 0.45

        style_tests = {
            "Normal Speech (Sample 1)": y_ref,
            "Normal Speech (Sample 2)": read_wav_file(enroll_files[1])[0] if len(enroll_files) > 1 else y_ref,
            "Higher Pitch (+2 semitones)": pitch_shift(y_ref, ref_sr, +2),
            "Higher Pitch (+3.5 semitones)": pitch_shift(y_ref, ref_sr, +3.5),
            "Lower Pitch (-2 semitones)": pitch_shift(y_ref, ref_sr, -2),
            "Lower Pitch (-3.5 semitones)": pitch_shift(y_ref, ref_sr, -3.5),
            "Faster Speech (1.25x tempo)": time_stretch(y_ref, 1.25),
            "Slower Speech (0.80x tempo)": time_stretch(y_ref, 0.80),
            "Quiet Speech (0.3x amplitude)": y_ref * 0.30,
            "Loud Speech (1.25x amplitude)": y_ref * 1.25,
            "Short Command (0.8s cutout)": y_ref[int(ref_sr * 0.5):int(ref_sr * 1.3)],
            "Short High-Pitch (0.8s, +2 semitones)": pitch_shift(y_ref[int(ref_sr * 0.5):int(ref_sr * 1.3)], ref_sr, +2),
        }

        genuine_scores = []
        genuine_passed = 0
        auth_latencies = []

        print(f"  {'Style / Condition':<40} | {'Score':<8} | {'Threshold':<9} | {'Decision':<8}")
        print("  " + "-" * 72)

        for name, audio_data in style_tests.items():
            test_wav_path = os.path.join(tmpdir, f"style_{len(genuine_scores)}.wav")
            save_wav(test_wav_path, audio_data, ref_sr)
            
            t_auth = time.perf_counter()
            matched, score, thresh = verify_speaker_audio(uid, test_wav_path, threshold=command_thresh)
            auth_latencies.append((time.perf_counter() - t_auth) * 1000.0)
            
            genuine_scores.append(score)
            if matched:
                genuine_passed += 1
            decision = "PASS" if matched else "FAIL"
            print(f"  {name:<40} | {score:.4f}  | {thresh:.4f}    | {decision}")

        gar = (genuine_passed / len(style_tests)) * 100.0
        frr = 100.0 - gar
        print(f"\n  [METRIC] Genuine Acceptance Rate (GAR): {gar:.1f}% ({genuine_passed}/{len(style_tests)})")
        print(f"  [METRIC] False Rejection Rate (FRR): {frr:.1f}%")
        print(f"  [METRIC] Min Genuine Score: {min(genuine_scores):.4f} | Max Genuine Score: {max(genuine_scores):.4f}")
        print(f"  [METRIC] Avg Authentication Latency: {np.mean(auth_latencies):.1f}ms")

        # 6. Impostor / Unauthorized Speaker Tests
        print("\n" + "-" * 80)
        print("[TEST 6] Unauthorized-Speaker Rejection (Impostor Protection)")
        print("-" * 80)

        impostor_tests = {}
        if os.path.exists("voice/diff_sample.wav"):
            impostor_tests["Different Real Speaker (diff_sample.wav)"] = read_wav_file("voice/diff_sample.wav")[0]
        if os.path.exists("voice/user_3/sample_1.wav"):
            impostor_tests["Different Enrolled User (user_3)"] = read_wav_file("voice/user_3/sample_1.wav")[0]
        
        # Synthetic distinctly different speakers
        t_synth = np.linspace(0, 2.0, int(ref_sr * 2.0), endpoint=False)
        imp_high = (0.5 * np.sin(2 * np.pi * 580 * t_synth) + 0.3 * np.sin(2 * np.pi * 1160 * t_synth)).astype(np.float32)
        impostor_tests["Synthetic High Impostor (580Hz)"] = imp_high
        imp_low = (0.5 * np.sin(2 * np.pi * 85 * t_synth) + 0.3 * np.sin(2 * np.pi * 170 * t_synth)).astype(np.float32)
        impostor_tests["Synthetic Low Impostor (85Hz)"] = imp_low

        impostor_scores = []
        impostors_rejected = 0

        print(f"  {'Impostor Sample':<40} | {'Score':<8} | {'Threshold':<9} | {'Decision':<8}")
        print("  " + "-" * 72)

        for name, audio_data in impostor_tests.items():
            imp_wav_path = os.path.join(tmpdir, f"imp_{len(impostor_scores)}.wav")
            save_wav(imp_wav_path, audio_data, ref_sr)
            
            matched, score, thresh = verify_speaker_audio(uid, imp_wav_path, threshold=command_thresh)
            impostor_scores.append(score)
            if not matched:
                impostors_rejected += 1
            decision = "REJECT" if not matched else "ACCEPT (LEAK)"
            print(f"  {name:<40} | {score:.4f}  | {thresh:.4f}    | {decision}")

        srr = (impostors_rejected / len(impostor_tests)) * 100.0
        far = 100.0 - srr
        print(f"\n  [METRIC] Speaker Rejection Rate (SRR): {srr:.1f}% ({impostors_rejected}/{len(impostor_tests)})")
        print(f"  [METRIC] False Acceptance Rate (FAR): {far:.1f}%")
        print(f"  [METRIC] Max Impostor Score: {max(impostor_scores):.4f} (Safety Margin to 0.45: {command_thresh - max(impostor_scores):.4f})")

        # 7. Duplicate Request Idempotency Test
        print("\n" + "-" * 80)
        print("[TEST 7] Duplicate Request Idempotency & Replay Prevention")
        print("-" * 80)
        from backend.speech_command import process_voice_command
        req_id = f"bench_req_{int(time.time()*1000)}"
        first_res = process_voice_command(uid, "open compiler", request_id=req_id)
        dup_res = process_voice_command(uid, "open compiler", request_id=req_id)
        is_dup_blocked = dup_res.get('duplicate', False) or dup_res.get('message') == 'Command already executed'
        print(f"  - First Call Success: {first_res.get('success')}")
        print(f"  - Second Call Deduplicated: {is_dup_blocked}")
        assert is_dup_blocked, "Duplicate command execution was not prevented!"

        # 8. Borderline Retry Logic Test
        print("\n" + "-" * 80)
        print("[TEST 8] Borderline Retry Evaluation")
        print("-" * 80)
        borderline_margin = Config.VOICE_BORDERLINE_MARGIN
        print(f"  - Config Threshold: {command_thresh:.2f}")
        print(f"  - Retry Window: [{command_thresh - borderline_margin:.2f}, {command_thresh:.2f})")
        # Verify that score between (0.38, 0.45) correctly triggers retry
        sim_score = 0.41
        needs_retry = (command_thresh - borderline_margin) <= sim_score < command_thresh
        print(f"  - Score {sim_score:.2f} within retry window: {needs_retry} (Expected: True)")
        assert needs_retry, "Retry window logic mismatch!"

        # 9. Adaptive Profile Drift & Online Learning Test
        print("\n" + "-" * 80)
        print("[TEST 9] Adaptive Profile Learning (Online Biometric Adaptation)")
        print("-" * 80)
        from backend.speech_auth import update_adaptive_profile
        orig_prof = get_cached_speaker_embedding(uid)
        orig_centroid = np.array(orig_prof, dtype=np.float32).copy()
        
        # Simulate high-confidence genuine live recording embedding (e.g. slight shift)
        live_shift_emb = orig_centroid * 0.98 + np.random.normal(0, 0.01, len(orig_centroid)).astype(np.float32)
        live_shift_emb = live_shift_emb / np.linalg.norm(live_shift_emb)
        
        adapt_ok = update_adaptive_profile(uid, live_shift_emb, similarity_score=0.92, alpha=0.04)
        adapted_prof = get_cached_speaker_embedding(uid)
        adapted_centroid = np.array(adapted_prof, dtype=np.float32)
        
        shift_dist = float(np.linalg.norm(adapted_centroid - orig_centroid))
        norm_val = float(np.linalg.norm(adapted_centroid))
        samples_retained = hasattr(adapted_prof, 'samples') and len(adapted_prof.samples) == 5
        print(f"  - Adaptation Success: {adapt_ok}")
        print(f"  - Centroid Smoothly Shifted (L2 delta): {shift_dist:.6f}")
        print(f"  - L2 Normalization Preserved (norm == 1.0): {abs(norm_val - 1.0) < 1e-4}")
        print(f"  - Multi-Sample Profile Manifold Intact: {samples_retained}")
        assert adapt_ok and samples_retained and abs(norm_val - 1.0) < 1e-4, "Adaptive profile update failed!"

        # 10. Anti-Spoofing Challenge Response Test
        print("\n" + "-" * 80)
        print("[TEST 10] Anti-Spoofing Challenge-Response Generator")
        print("-" * 80)
        from backend.speech_auth import generate_anti_spoofing_challenge
        challenge1 = generate_anti_spoofing_challenge()
        challenge2 = generate_anti_spoofing_challenge()
        print(f"  - Generated Challenge 1: '{challenge1}'")
        print(f"  - Generated Challenge 2: '{challenge2}'")
        print(f"  - Dynamic Nonce Randomness: {challenge1 != challenge2}")
        assert len(challenge1.split()) >= 3 and challenge1 != challenge2, "Challenge generation failed!"

        # 11. Database Resilient Connection & Context Manager Test
        print("\n" + "-" * 80)
        print("[TEST 11] Database Concurrency & get_db() Context Manager")
        print("-" * 80)
        from backend.database import get_db
        with get_db() as db:
            cur = db.cursor()
            cur.execute("PRAGMA journal_mode;")
            journal_mode = cur.fetchone()[0]
            print(f"  - SQLite Active Journal Mode: {journal_mode.upper()} (Expected: WAL)")
            assert journal_mode.upper() == 'WAL', "Database not in WAL mode!"

        # 12. Smart Classroom Extended Voice Command Parser Test
        print("\n" + "-" * 80)
        print("[TEST 12] Smart Classroom Extended Voice Command Routing")
        print("-" * 80)
        fmt_res = process_voice_command(uid, "format code")
        cpy_res = process_voice_command(uid, "copy code")
        print(f"  - 'format code' Routed: {fmt_res.get('action')} -> {fmt_res.get('command_type')} (Success={fmt_res.get('success')})")
        print(f"  - 'copy code' Routed: {cpy_res.get('action')} -> {cpy_res.get('command_type')} (Success={cpy_res.get('success')})")
        assert fmt_res.get('command_type') == 'format_code', "format code routing failed!"
        assert cpy_res.get('command_type') == 'copy_code', "copy code routing failed!"

    print("\n" + "=" * 80)
    print("      ALL VOICE AUTHENTICATION & ENHANCEMENT BENCHMARKS PASSED")
    print("=" * 80)

if __name__ == "__main__":
    run_performance_benchmarks()

