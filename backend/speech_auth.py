import os
import io
import sys
import wave
import struct
import logging
import time
import json
import traceback
import subprocess
import threading
import numpy as np
from config import Config
from backend.database import (
    save_voice_embedding, load_voice_embedding, update_voice_status, update_last_voice_login,
    save_voice_profile, get_voice_profile, log_authentication_attempt, get_user_by_id
)

try:
    import soundfile as sf
except ImportError:
    sf = None

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

try:
    import torch
    import torchaudio
    import speechbrain
    from speechbrain.inference.speaker import SpeakerRecognition, EncoderClassifier
    from speechbrain.utils.fetching import LocalStrategy
except ImportError:
    torch = None
    torchaudio = None
    speechbrain = None

try:
    import scipy.signal as scipy_signal
except ImportError:
    scipy_signal = None

voice_logger = logging.getLogger('voice_logger')

_speechbrain_model = None
_speechbrain_lock = threading.Lock()
_ACTIVE_SPEAKER_CACHE = {}

class CachedEmbedding(np.ndarray):
    """Subclass of np.ndarray that transparently carries optional multi-sample enrollment vectors."""
    samples = None

def make_cached_embedding(centroid, samples=None):
    """Wrap centroid vector into CachedEmbedding ndarray with attached normalized sample vectors."""
    obj = np.asarray(centroid, dtype=np.float32).view(CachedEmbedding)
    if samples:
        normed_samples = []
        for s in samples:
            s_arr = np.array(s, dtype=np.float32).flatten()
            s_norm = np.linalg.norm(s_arr)
            if s_norm > 0:
                s_arr = s_arr / s_norm
            normed_samples.append(s_arr.astype(np.float32))
        obj.samples = normed_samples
    else:
        obj.samples = None
    return obj

def cache_speaker_embedding(user_id, embedding_array, samples=None):
    """Cache active user speaker embedding in memory with optional multi-sample profile."""
    if embedding_array is not None:
        if isinstance(embedding_array, dict):
            centroid = embedding_array.get('centroid', embedding_array)
            samples = embedding_array.get('samples', samples)
        else:
            centroid = embedding_array

        emb = np.array(centroid, dtype=np.float32).flatten()
        norm = np.linalg.norm(emb)
        if norm > 0:
            emb = emb / norm
        cached_obj = make_cached_embedding(emb, samples=samples)
        _ACTIVE_SPEAKER_CACHE[int(user_id)] = cached_obj

def get_cached_speaker_embedding(user_id):
    """Get speaker embedding for user_id from RAM cache, voice_profiles table, or disk."""
    uid = int(user_id) if user_id else None
    if not uid:
        return None
    if uid in _ACTIVE_SPEAKER_CACHE:
        return _ACTIVE_SPEAKER_CACHE[uid]
    
    # 1. Try loading from database voice_profiles table
    try:
        profile = get_voice_profile(uid)
        if profile and profile.get('speechbrain_embedding_data'):
            data = profile['speechbrain_embedding_data']
            if isinstance(data, dict):
                centroid = data.get('centroid')
                samples = data.get('samples')
            else:
                centroid = data
                samples = None
            cache_speaker_embedding(uid, centroid, samples=samples)
            return _ACTIVE_SPEAKER_CACHE[uid]
    except Exception as e:
        voice_logger.warning(f"Notice loading voice profile from database for user {uid}: {e}")

    # 2. Try loading from local .npy file
    emb = load_embedding(uid)
    if emb is not None:
        cache_speaker_embedding(uid, emb)
        return _ACTIVE_SPEAKER_CACHE[uid]
    return None


def get_voice_logger():
    """Get designated voice logger for logging to logs/voice.log."""
    return logging.getLogger('voice_logger')

def ensure_wav_16k_mono_pcm16(audio_path):
    """
    Validate and automatically convert any audio format (WebM, MP3, OGG, FLAC, AAC, Stereo, 44.1k/48k)
    into standard 16000 Hz Mono 16-bit PCM WAV before feature extraction or embedding generation.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    file_size = os.path.getsize(audio_path)
    if file_size == 0:
        raise ValueError(f"Audio file is empty (0 bytes): {audio_path}. Microphone capture failed.")

    needs_conversion = False

    # 1. Quick magic byte check for RIFF/WAVE header
    try:
        with open(audio_path, 'rb') as f:
            header_12 = f.read(12)
            if not (header_12[:4] == b'RIFF' and header_12[8:12] == b'WAVE'):
                needs_conversion = True
    except Exception:
        needs_conversion = True

    # 2. Inspect audio properties if it is already a WAV file
    if not needs_conversion:
        try:
            with wave.open(audio_path, 'rb') as wf:
                channels = wf.getnchannels()
                sample_rate = wf.getframerate()
                sampwidth = wf.getsampwidth()
                if channels != 1 or sample_rate != 16000 or sampwidth != 2:
                    needs_conversion = True
        except Exception:
            needs_conversion = True

    # 3. Perform conversion if format or sample rate does not match 16k Mono PCM 16-bit
    if needs_conversion:
        print("Audio Converted")
        voice_logger.info(f"Audio format conversion required for: {audio_path}")

        temp_out = audio_path + ".converted_16k.wav"
        converted = False

        # Attempt 1: Pure-Python SoundFile + SciPy/NumPy conversion (instant, 0 external deps)
        if sf is not None:
            try:
                data, in_sr = sf.read(audio_path, dtype='float32')
                if data.ndim > 1:
                    data = np.mean(data, axis=1)
                if in_sr != 16000 and len(data) > 0:
                    if scipy_signal is not None:
                        new_len = int(round(len(data) * 16000.0 / float(in_sr)))
                        data = scipy_signal.resample(data, new_len)
                    else:
                        x_old = np.linspace(0, len(data), len(data), endpoint=False)
                        new_len = int(round(len(data) * 16000.0 / float(in_sr)))
                        x_new = np.linspace(0, len(data), new_len, endpoint=False)
                        data = np.interp(x_new, x_old, data)
                # Clip to int16 range and write with wave module
                int16_samples = (np.clip(data, -1.0, 1.0) * 32767.0).astype(np.int16)
                with wave.open(temp_out, 'wb') as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(int16_samples.tobytes())
                if os.path.exists(temp_out) and os.path.getsize(temp_out) > 44:
                    os.replace(temp_out, audio_path)
                    converted = True
                    voice_logger.info(f"Audio converted via SoundFile to 16000Hz Mono 16-bit PCM WAV: {audio_path}")
            except Exception as sf_conv_err:
                voice_logger.debug(f"SoundFile conversion notice: {sf_conv_err}")
                if os.path.exists(temp_out):
                    try:
                        os.remove(temp_out)
                    except Exception:
                        pass

        # Attempt 2: Standard library wave + numpy (if it was an uncompressed WAV)
        if not converted:
            try:
                with wave.open(audio_path, 'rb') as wf_in:
                    n_ch = wf_in.getnchannels()
                    sw = wf_in.getsampwidth()
                    in_sr = wf_in.getframerate()
                    frames = wf_in.readframes(wf_in.getnframes())

                if sw == 2:
                    raw_data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                elif sw == 4:
                    raw_data = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
                elif sw == 1:
                    raw_data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
                else:
                    raw_data = np.frombuffer(frames, dtype=np.float32)

                if n_ch > 1 and len(raw_data) >= n_ch:
                    raw_data = raw_data.reshape(-1, n_ch).mean(axis=1)

                if in_sr != 16000 and len(raw_data) > 0:
                    x_old = np.linspace(0, len(raw_data), len(raw_data), endpoint=False)
                    new_len = int(round(len(raw_data) * 16000.0 / float(in_sr)))
                    x_new = np.linspace(0, len(raw_data), new_len, endpoint=False)
                    raw_data = np.interp(x_new, x_old, raw_data)

                int16_samples = (np.clip(raw_data, -1.0, 1.0) * 32767.0).astype(np.int16)
                with wave.open(temp_out, 'wb') as wf_out:
                    wf_out.setnchannels(1)
                    wf_out.setsampwidth(2)
                    wf_out.setframerate(16000)
                    wf_out.writeframes(int16_samples.tobytes())
                if os.path.exists(temp_out) and os.path.getsize(temp_out) > 44:
                    os.replace(temp_out, audio_path)
                    converted = True
                    voice_logger.info(f"Audio converted via wave+numpy to 16000Hz Mono 16-bit PCM WAV: {audio_path}")
            except Exception as wave_conv_err:
                voice_logger.debug(f"wave+numpy conversion notice: {wave_conv_err}")
                if os.path.exists(temp_out):
                    try:
                        os.remove(temp_out)
                    except Exception:
                        pass

        # Attempt 3: FFmpeg (via imageio_ffmpeg or system ffmpeg for compressed formats)
        if not converted:
            ffmpeg_exe = None
            if imageio_ffmpeg is not None:
                try:
                    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
                except Exception:
                    pass
            if not ffmpeg_exe:
                ffmpeg_exe = "ffmpeg"

            cmd = [
                ffmpeg_exe, "-y",
                "-i", audio_path,
                "-vn",
                "-acodec", "pcm_s16le",
                "-ac", "1",
                "-ar", "16000",
                temp_out
            ]

            try:
                result = subprocess.run(cmd, capture_output=True, text=True, check=True)
                if not os.path.exists(temp_out) or os.path.getsize(temp_out) == 0:
                    raise RuntimeError(f"FFmpeg conversion output empty. Error: {result.stderr}")
                os.replace(temp_out, audio_path)
                converted = True
                voice_logger.info(f"Audio converted successfully via FFmpeg to 16000Hz Mono 16-bit PCM WAV: {audio_path}")
            except Exception as conv_err:
                if os.path.exists(temp_out):
                    try:
                        os.remove(temp_out)
                    except Exception:
                        pass
                voice_logger.error(f"Automatic audio conversion failed on {audio_path}: {conv_err}")
                raise RuntimeError(f"Failed to automatically convert audio to 16kHz PCM WAV: {conv_err}")

    return audio_path

def _init_speechbrain():
    """Lazy-load SpeechBrain ECAPA-TDNN model once during startup with thread safety and CPU thread optimization."""
    global _speechbrain_model
    if _speechbrain_model is not None:
        return _speechbrain_model

    with _speechbrain_lock:
        if _speechbrain_model is not None:
            return _speechbrain_model

        model_dir = os.path.join(Config.BASE_DIR, 'models', 'speechbrain')
        if not os.path.exists(model_dir) or not os.listdir(model_dir):
            _speechbrain_model = "FALLBACK_MFCC"
            voice_logger.info("SpeechBrain model files not found locally, using 78 MFCC feature acoustic engine.")
            return _speechbrain_model

        try:
            import torch
            from speechbrain.inference.speaker import SpeakerRecognition, EncoderClassifier
            from speechbrain.utils.fetching import LocalStrategy

            # Bound PyTorch CPU threads to prevent excessive CPU usage and heating
            try:
                cpu_count = os.cpu_count() or 4
                torch.set_num_threads(min(4, max(1, cpu_count // 2)))
                torch.set_num_interop_threads(1)
            except Exception:
                pass

            # Verify required model files exist
            for ckpt in ['classifier.ckpt', 'embedding_model.ckpt', 'hyperparams.yaml']:
                if not os.path.exists(os.path.join(model_dir, ckpt)):
                    raise FileNotFoundError(f"Missing SpeechBrain checkpoint: {ckpt}")

            t0 = time.perf_counter()
            try:
                _speechbrain_model = SpeakerRecognition.from_hparams(
                    source="speechbrain/spkrec-ecapa-voxceleb",
                    savedir=model_dir,
                    local_strategy=LocalStrategy.COPY,
                    run_opts={"device": "cpu"}
                )
            except Exception:
                _speechbrain_model = EncoderClassifier.from_hparams(
                    source="speechbrain/spkrec-ecapa-voxceleb",
                    savedir=model_dir,
                    local_strategy=LocalStrategy.COPY,
                    run_opts={"device": "cpu"}
                )

            startup_ms = (time.perf_counter() - t0) * 1000.0
            print("SpeechBrain Initialized")
            print("SpeechBrain Loaded Successfully")
            voice_logger.info(f"[VOICE-PERF] Action=MODEL_INIT | Model=SpeechBrain ECAPA-TDNN | StartupTime={startup_ms:.1f}ms | Device=CPU")
            return _speechbrain_model
        except Exception as e:
            voice_logger.error(f"SpeechBrain/PyTorch initialization error: {e}\n{traceback.format_exc()}")
            _speechbrain_model = "FALLBACK_MFCC"
            return _speechbrain_model

def read_wav_file(audio_path_or_bytes, target_sr=16000):
    """
    Read WAV audio file or in-memory WAV bytes buffer ensuring 16000 Hz Mono 16-bit PCM format.
    Returns (samples_float32, sample_rate).
    """
    if isinstance(audio_path_or_bytes, (bytes, bytearray, io.BytesIO)):
        bio = io.BytesIO(audio_path_or_bytes) if isinstance(audio_path_or_bytes, (bytes, bytearray)) else audio_path_or_bytes
        bio.seek(0)
        data = None
        sr = target_sr

        if sf is not None:
            try:
                data, sr = sf.read(bio, dtype='float32')
                if data.ndim > 1:
                    data = np.mean(data, axis=1)
            except Exception as e:
                voice_logger.debug(f"SoundFile in-memory read notice: {e}")

        if data is None:
            try:
                bio.seek(0)
                with wave.open(bio, 'rb') as wf:
                    n_channels = wf.getnchannels()
                    sampwidth = wf.getsampwidth()
                    sr = wf.getframerate()
                    frames = wf.readframes(wf.getnframes())

                    if sampwidth == 2:
                        data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                    elif sampwidth == 4:
                        data = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
                    elif sampwidth == 1:
                        data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
                    else:
                        data = np.frombuffer(frames, dtype=np.float32)

                    if n_channels > 1 and len(data) >= n_channels:
                        data = data.reshape(-1, n_channels).mean(axis=1)
            except Exception as e:
                voice_logger.warning(f"wave.open in-memory read failed: {e}")
                data = np.zeros(0, dtype=np.float32)

        if data is None:
            data = np.zeros(0, dtype=np.float32)

        # Resample if sample rate differs from target_sr
        if sr != target_sr and len(data) > 0:
            if scipy_signal is not None:
                new_len = int(round(len(data) * float(target_sr) / float(sr)))
                data = scipy_signal.resample(data, new_len)
            else:
                indices = np.round(np.arange(0, len(data), float(sr) / float(target_sr))).astype(int)
                indices = indices[indices < len(data)]
                data = data[indices]
            sr = target_sr

        duration = float(len(data)) / float(sr) if sr and len(data) > 0 else 0.0
        return data.astype(np.float32), sr

    audio_path = str(audio_path_or_bytes)
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    # Ensure format = WAV, 16000 Hz, Mono, 16-bit PCM (convert if needed)
    ensure_wav_16k_mono_pcm16(audio_path)

    data = None
    sr = target_sr

    if sf is not None:
        try:
            data, sr = sf.read(audio_path, dtype='float32')
            if data.ndim > 1:
                data = np.mean(data, axis=1)
        except Exception as e:
            voice_logger.warning(f"SoundFile read notice on {audio_path}: {e}")

    if data is None:
        with wave.open(audio_path, 'rb') as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sr = wf.getframerate()
            frames = wf.readframes(wf.getnframes())

            if sampwidth == 2:
                data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
            elif sampwidth == 4:
                data = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
            elif sampwidth == 1:
                data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            else:
                data = np.frombuffer(frames, dtype=np.float32)

            if n_channels > 1 and len(data) >= n_channels:
                data = data.reshape(-1, n_channels).mean(axis=1)

    duration = float(len(data)) / float(sr) if sr and len(data) > 0 else 0.0

    print("Recording saved successfully")
    print(f"Path: {audio_path}")
    print(f"Duration: {duration:.2f}s")
    print(f"Sample Rate: {sr}")
    print("Channels: 1")

    voice_logger.info(f"Recording saved successfully | Path: {audio_path} | Duration: {duration:.2f}s | Sample Rate: {sr} | Channels: 1")

    if duration < 0.25:
        raise ValueError(f"Recording duration {duration:.2f}s is too short. Please speak clearly.")

    return data.astype(np.float32), sr

def validate_audio_quality(y, sr=16000, min_duration=0.35, is_enrollment=False):
    """
    Validates audio recording quality before enrollment or verification:
    1. Checks minimum duration.
    2. Checks for silence or low SNR (RMS < 0.003).
    3. Checks for digital clipping (> 12% samples saturated).
    Returns (is_valid, error_message).
    """
    if y is None or len(y) == 0:
        return False, "Audio recording is empty or not received."

    duration = float(len(y)) / float(sr)
    req_dur = 1.2 if is_enrollment else min_duration
    if duration < req_dur:
        return False, f"Audio recording too short ({duration:.2f}s). Please speak clearly for at least {req_dur:.1f}s."

    # RMS Energy / Silence check
    rms = float(np.sqrt(np.mean(y ** 2)))
    if rms < 0.003:
        return False, "Audio is too quiet or silent. Please speak closer to your microphone."

    # Severe clipping check
    clipping_ratio = float(np.sum(np.abs(y) >= 0.98)) / float(len(y))
    if clipping_ratio > 0.12:
        return False, "Microphone audio is distorted or clipping. Please lower input volume or step back slightly."

    return True, None

def apply_bandpass_filter(y, sr=16000, low=80.0, high=7600.0):
    """
    Bandpass Filter (80Hz high-pass to preserve low male fundamental pitch F0 while removing DC/rumble,
    7600Hz low-pass to preserve high pitch harmonics while eliminating hiss/switching noise).
    Uses scipy.signal Butterworth 2nd order if available, or 1-pole recursive IIR fallback.
    """
    if len(y) <= 1:
        return y.astype(np.float32)

    if scipy_signal is not None:
        try:
            nyq = 0.5 * sr
            low_norm = max(10.0, low) / nyq
            high_norm = min(nyq - 50.0, high) / nyq
            b, a = scipy_signal.butter(2, [low_norm, high_norm], btype='band')
            return scipy_signal.lfilter(b, a, y).astype(np.float32)
        except Exception as e:
            voice_logger.warning(f"Butterworth filter notice: {e}, falling back to IIR.")

    # High-pass 1-pole filter fallback
    R_high = float(np.exp(-2.0 * np.pi * low / sr))
    hp_y = np.empty_like(y)
    hp_y[0] = y[0]
    for n in range(1, len(y)):
        hp_y[n] = y[n] - y[n-1] + R_high * hp_y[n-1]

    # Low-pass 1-pole filter fallback
    R_low = float(np.exp(-2.0 * np.pi * high / sr))
    lp_y = np.empty_like(hp_y)
    lp_y[0] = hp_y[0]
    for n in range(1, len(hp_y)):
        lp_y[n] = (1.0 - R_low) * hp_y[n] + R_low * lp_y[n-1]

    return lp_y.astype(np.float32)

def apply_spectral_noise_reduction(y, sr=16000, alpha=0.35, beta=0.15):
    """
    Spectral Noise Reduction via STFT Spectral Subtraction:
    Estimates stationary background noise floor (fan, AC, projector, room ambience)
    from lowest-energy spectral frames with calibrated alpha=0.35 and spectral floor beta=0.15
    to suppress noise without carving into vocal formants or pitch harmonics.
    Pads signal symmetrically before STFT to eliminate edge normalization distortions.
    """
    n_fft = 512
    hop = 160
    if len(y) < n_fft:
        return y.astype(np.float32)

    try:
        pad_len = n_fft
        y_pad = np.pad(y, (pad_len, pad_len), mode='reflect')
        num_frames = (len(y_pad) - n_fft) // hop + 1
        if num_frames < 3:
            return y.astype(np.float32)

        # Extract sliding frames
        indices = np.tile(np.arange(0, n_fft), (num_frames, 1)) + np.tile(np.arange(0, num_frames * hop, hop), (n_fft, 1)).T
        frames = y_pad[indices]
        window = np.hanning(n_fft)
        windowed = frames * window

        # STFT & Polar decomposition
        stft = np.fft.rfft(windowed, n=n_fft)
        mag = np.abs(stft)
        phase = np.angle(stft)

        # Estimate stationary noise spectrum from the bottom 15% energy frames
        energies = np.sum(mag ** 2, axis=1)
        k = max(1, int(num_frames * 0.15))
        noise_idx = np.argsort(energies)[:k]
        noise_spec = np.mean(mag[noise_idx], axis=0)

        # Spectral Subtraction with safety spectral floor
        clean_mag = np.maximum(mag - alpha * noise_spec, beta * mag)
        clean_stft = clean_mag * np.exp(1j * phase)
        inv = np.fft.irfft(clean_stft, n=n_fft)

        # Overlap-add reconstruction
        out_pad = np.zeros(len(y_pad), dtype=np.float32)
        norm_pad = np.zeros(len(y_pad), dtype=np.float32)
        for i in range(num_frames):
            st = i * hop
            out_pad[st:st+n_fft] += (inv[i] * window).astype(np.float32)
            norm_pad[st:st+n_fft] += (window ** 2).astype(np.float32)

        valid_norm = np.maximum(norm_pad, 1e-4)
        cleaned_pad = out_pad / valid_norm
        cleaned = cleaned_pad[pad_len : pad_len + len(y)].astype(np.float32)
        return cleaned
    except Exception as e:
        voice_logger.warning(f"Spectral noise reduction notice: {e}")
        return y.astype(np.float32)

def apply_vad_and_trim(y, sr=16000, margin_ms=150):
    """
    Adaptive Voice Activity Detection (VAD) & Silence Trimming:
    1. Computes short-term energy envelope across 25ms frames.
    2. Dynamically isolates speech regions from ambient silence and background chatter.
    3. Rejects isolated impulse spikes (< 30ms, such as keyboard clicks and desk taps).
    4. Padded with 150ms boundary margins to preserve onset plosives and rising/falling pitch endings.
    """
    frame_len = int(sr * 0.025)  # 25ms frames
    hop_len = int(sr * 0.010)    # 10ms hop
    if len(y) < frame_len * 2:
        return y.astype(np.float32)

    num_frames = (len(y) - frame_len) // hop_len + 1
    if num_frames < 2:
        return y.astype(np.float32)

    indices = np.tile(np.arange(0, frame_len), (num_frames, 1)) + np.tile(np.arange(0, num_frames * hop_len, hop_len), (frame_len, 1)).T
    frames = y[indices]
    energies = np.sum(frames ** 2, axis=1) / frame_len

    min_e = float(np.percentile(energies, 10))
    max_e = float(np.percentile(energies, 95))
    if max_e <= min_e:
        return y.astype(np.float32)

    thresh = min_e + 0.10 * (max_e - min_e)
    is_speech = energies > thresh

    # Impulse noise rejection: require at least 2 out of 3 consecutive frames (reject single click spikes)
    cleaned_speech = np.zeros_like(is_speech)
    for i in range(len(is_speech)):
        if is_speech[i]:
            left = max(0, i - 1)
            right = min(len(is_speech), i + 2)
            if np.sum(is_speech[left:right]) >= 2:
                cleaned_speech[i] = True

    active_idx = np.where(cleaned_speech)[0]
    if len(active_idx) == 0:
        return y.astype(np.float32)

    margin_frames = int((margin_ms / 1000.0) / (hop_len / sr))
    start_frame = max(0, active_idx[0] - margin_frames)
    end_frame = min(num_frames - 1, active_idx[-1] + margin_frames)

    start_sample = start_frame * hop_len
    end_sample = min(len(y), end_frame * hop_len + frame_len)

    if end_sample - start_sample >= int(sr * 0.35):
        return y[start_sample:end_sample].astype(np.float32)
    return y.astype(np.float32)

def apply_rms_normalization(y, target_rms=0.10, max_gain=10.0):
    """
    Automatic Volume Normalization via RMS Normalization (-20 dBFS standard):
    Equalizes audio level across different microphone distances and vocal volumes.
    Includes soft peak limiter to prevent digital clipping distortion.
    """
    rms = float(np.sqrt(np.mean(y ** 2))) if len(y) > 0 else 0.0
    if rms > 1e-5:
        gain = min(max_gain, target_rms / rms)
        y = y * gain

    # Soft peak limiter
    peak = float(np.max(np.abs(y))) if len(y) > 0 else 0.0
    if peak > 0.98:
        y = y / peak * 0.98

    return y.astype(np.float32)

def preprocess_audio(audio_path_or_array, sr=16000):
    """
    Unified Audio Preprocessing Pipeline (Used identically across Enrollment, Verification, Login & Commands):
    1. Sample rate conversion to target 16000 Hz, mono channel, float32 PCM.
    2. Bandpass filtering: 80Hz high-pass + 7600Hz low-pass (preserves vocal pitch range).
    3. Spectral noise reduction: suppresses stationary room & AC/fan hum with gentle alpha=0.35.
    4. Adaptive Voice Activity Detection (VAD) & silence trimming (150ms margins).
    5. Automatic volume normalization: RMS normalization to -20 dBFS with soft limiting.
    6. Seamless frame stabilization: SpeechBrain supports length >= 0.5s natively.
       For very short utterances (< 0.7s), uses smooth symmetric reflection padding instead of periodic click seams.
    7. Final peak normalization.
    Returns 1D float32 numpy audio array.
    """
    if isinstance(audio_path_or_array, (str, os.PathLike, bytes, bytearray, io.BytesIO)):
        y, orig_sr = read_wav_file(audio_path_or_array, target_sr=sr)
    else:
        y = np.array(audio_path_or_array, dtype=np.float32)
        if y.ndim > 1:
            y = np.mean(y, axis=1)

    if len(y) == 0:
        return np.zeros(sr, dtype=np.float32)

    # 1. Bandpass filter (80Hz - 7600Hz)
    y = apply_bandpass_filter(y, sr=sr, low=80.0, high=7600.0)

    # 2. Spectral Noise Reduction (stationary room & AC/fan suppression)
    y = apply_spectral_noise_reduction(y, sr=sr, alpha=0.35, beta=0.15)

    # 3. Voice Activity Detection & Adaptive Silence Trimming
    y = apply_vad_and_trim(y, sr=sr, margin_ms=150)

    # 4. Automatic Volume Normalization (RMS level standardization)
    y = apply_rms_normalization(y, target_rms=0.10, max_gain=10.0)

    # 5. Seamless frame stabilization: smooth symmetric reflection for short utterances (< 0.7s)
    min_stabilize_len = int(sr * 0.7)
    if 0 < len(y) < min_stabilize_len:
        pad_needed = min_stabilize_len - len(y)
        pad_left = pad_needed // 2
        pad_right = pad_needed - pad_left
        y = np.pad(y, (pad_left, pad_right), mode='reflect')

    # 6. Final Peak Normalization
    max_after = float(np.max(np.abs(y))) if len(y) > 0 else 0.0
    if max_after > 0:
        y = y / max_after * 0.98

    return y.astype(np.float32)

def _hz_to_mel(hz):
    return 2595.0 * np.log10(1.0 + hz / 700.0)

def _mel_to_hz(mel):
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)

def _create_mel_filterbank(n_filters=13, n_fft=512, sr=16000):
    """Generate triangular Mel-filterbank matrix."""
    low_hz = 0
    high_hz = sr / 2
    low_mel = _hz_to_mel(low_hz)
    high_mel = _hz_to_mel(high_hz)

    mel_points = np.linspace(low_mel, high_mel, n_filters + 2)
    hz_points = _mel_to_hz(mel_points)

    bin_points = np.floor((n_fft + 1) * hz_points / sr).astype(int)
    bank = np.zeros((n_filters, int(n_fft // 2 + 1)))

    for i in range(1, n_filters + 1):
        left = bin_points[i - 1]
        center = bin_points[i]
        right = bin_points[i + 1]

        for k in range(left, center):
            bank[i - 1, k] = (k - bin_points[i - 1]) / (bin_points[i] - bin_points[i - 1] + 1e-10)
        for k in range(center, right):
            bank[i - 1, k] = (bin_points[i + 1] - k) / (bin_points[i + 1] - bin_points[i] + 1e-10)

    return bank

def compute_deltas(features, N=2):
    """
    Compute delta (first/second-order dynamic derivatives) coefficients.
    features: 2D array of shape (n_features, time_frames).
    Returns: delta matrix of identical shape.
    """
    n_feat, n_frames = features.shape
    if n_frames <= 1:
        return np.zeros_like(features)

    denominator = 2.0 * sum(n ** 2 for n in range(1, N + 1))
    padded = np.pad(features, ((0, 0), (N, N)), mode='edge')
    deltas = np.zeros_like(features)

    for n in range(1, N + 1):
        deltas += n * (padded[:, N + n : N + n + n_frames] - padded[:, N - n : N - n + n_frames])

    return deltas / denominator

def extract_mfcc(y, sr=16000, n_mfcc=13):
    """
    Extract 13 MFCC Coefficients using pure NumPy implementation.
    Settings: 16kHz sample rate, 25ms frame length (400 samples), 10ms hop length (160 samples).
    Returns 2D array of shape (n_mfcc, time_frames).
    """
    frame_len = int(sr * 0.025)  # 400 samples
    hop_len = int(sr * 0.010)    # 160 samples
    n_fft = 512

    if len(y) < frame_len:
        y = np.pad(y, (0, frame_len - len(y)), mode='constant')

    num_frames = max(1, int(np.ceil((len(y) - frame_len) / hop_len)) + 1)
    pad_len = (num_frames - 1) * hop_len + frame_len
    y_padded = np.pad(y, (0, max(0, pad_len - len(y))), mode='constant')

    # Frame windowing
    indices = np.tile(np.arange(0, frame_len), (num_frames, 1)) + np.tile(np.arange(0, num_frames * hop_len, hop_len), (frame_len, 1)).T
    frames = y_padded[indices]
    window = np.hamming(frame_len)
    frames = frames * window

    # FFT & Power Spectrum
    mag_frames = np.abs(np.fft.rfft(frames, n=n_fft))
    pow_frames = (1.0 / n_fft) * (mag_frames ** 2)

    # Mel Filterbank
    fb = _create_mel_filterbank(n_filters=n_mfcc, n_fft=n_fft, sr=sr)
    mel_energies = np.dot(pow_frames, fb.T)
    mel_energies = np.where(mel_energies <= 0, np.finfo(float).eps, mel_energies)
    log_mel_energies = np.log(mel_energies)

    # Discrete Cosine Transform (DCT-II)
    N = log_mel_energies.shape[1]
    k = np.arange(N).reshape(1, N)
    n = np.arange(N).reshape(N, 1)
    basis = np.cos(np.pi * (2 * n + 1) * k / (2.0 * N))
    basis[:, 0] *= 1.0 / np.sqrt(2.0)
    basis *= np.sqrt(2.0 / N)
    mfcc = np.dot(log_mel_energies, basis)
    return mfcc.T

def extract_complete_mfcc_vector(y, sr=16000, n_mfcc=13):
    """
    Extract 13 Base MFCC + 13 Delta + 13 Delta-Delta coefficients = 39-dimensional acoustic matrix.
    Pools mean and standard deviation across time to form a standardized 78-dim acoustic feature vector.
    """
    base_mfcc = extract_mfcc(y, sr=sr, n_mfcc=n_mfcc)
    delta_mfcc = compute_deltas(base_mfcc, N=2)
    deltadelta_mfcc = compute_deltas(delta_mfcc, N=2)

    # Stack along feature dimension: (39, time_frames)
    full_39 = np.vstack([base_mfcc, delta_mfcc, deltadelta_mfcc])

    # Statistical pooling across time frames: Mean (39) + Std (39) = 78 dims
    mean_vec = np.mean(full_39, axis=1)
    std_vec = np.std(full_39, axis=1)
    pooled_vector = np.concatenate([mean_vec, std_vec])

    norm = np.linalg.norm(pooled_vector)
    if norm > 0:
        pooled_vector = pooled_vector / norm

    return pooled_vector.astype(np.float32)

def generate_embedding(audio_path_or_y):
    """
    Generate Speaker Embedding Vector:
    Pipeline: Audio -> Preprocessing -> SpeechBrain ECAPA-TDNN (torch.inference_mode single-pass) -> L2 Normalization.
    Reuses preprocessed audio if already an array.
    """
    if isinstance(audio_path_or_y, (str, os.PathLike)):
        ensure_wav_16k_mono_pcm16(str(audio_path_or_y))
        print("Audio Loaded")
        y = preprocess_audio(audio_path_or_y, sr=Config.VOICE_SAMPLE_RATE)
    elif isinstance(audio_path_or_y, (bytes, bytearray, io.BytesIO)):
        y = preprocess_audio(audio_path_or_y, sr=Config.VOICE_SAMPLE_RATE)
    else:
        # Preprocessed array
        y = np.array(audio_path_or_y, dtype=np.float32)
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        min_stabilize_len = int(Config.VOICE_SAMPLE_RATE * 0.7)
        if 0 < len(y) < min_stabilize_len:
            pad_needed = min_stabilize_len - len(y)
            pad_left = pad_needed // 2
            pad_right = pad_needed - pad_left
            y = np.pad(y, (pad_left, pad_right), mode='reflect')

    duration = float(len(y)) / float(Config.VOICE_SAMPLE_RATE)
    sb_model = _init_speechbrain()

    emb_vector = None
    if sb_model != "FALLBACK_MFCC":
        try:
            import torch

            signal = torch.tensor(y, dtype=torch.float32)

            # Validate Tensor Shape: SpeechBrain expects [1, samples]
            if signal.ndim == 1:
                signal = signal.unsqueeze(0)
            elif signal.ndim > 2:
                signal = signal.squeeze()
                if signal.ndim == 1:
                    signal = signal.unsqueeze(0)

            # Validate Tensor Properties
            if signal.numel() == 0 or torch.isnan(signal).any() or torch.isinf(signal).any():
                raise ValueError("Invalid audio tensor: tensor is empty or contains NaN/Inf values.")

            print("Audio Loaded Successfully")
            print(f"Duration: {duration:.2f}s")
            print(f"Sample Rate: {Config.VOICE_SAMPLE_RATE}")
            print(f"Tensor Shape: {list(signal.shape)}")
            print("Channels: 1")

            print("Generating Embedding")
            print("Generating Speaker Embeddings...")

            with torch.inference_mode():
                raw_emb = sb_model.encode_batch(signal)
                full_emb = raw_emb.squeeze().cpu().numpy()

            if full_emb is not None and len(full_emb) > 0 and np.all(np.isfinite(full_emb)):
                fn = np.linalg.norm(full_emb)
                if fn > 0:
                    emb_vector = full_emb / fn
                else:
                    emb_vector = full_emb

            if emb_vector is None or len(emb_vector) == 0:
                raise ValueError("Embedding returned None or empty from SpeechBrain.")
            if not np.all(np.isfinite(emb_vector)):
                raise ValueError("SpeechBrain embedding contains non-finite numbers (NaN or Inf).")

            print(f"Embedding Shape: {emb_vector.shape}")
            print(f"Embedding Size: {emb_vector.size}")
            print("Embedding Generated")
            print("Embedding Generated Successfully")

        except Exception as e:
            voice_logger.error(f"SpeechBrain Error during embedding generation: {e}\n{traceback.format_exc()}")
            print(f"SpeechBrain Error: {e}")
            emb_vector = None

    if emb_vector is None:
        print("MFCC Extracted")
        emb_vector = extract_complete_mfcc_vector(y, sr=Config.VOICE_SAMPLE_RATE, n_mfcc=Config.VOICE_N_MFCC)
        print(f"Embedding Shape: {emb_vector.shape}")
        print(f"Embedding Size: {emb_vector.size}")
        print("Embedding Generated Successfully")

    # Validate final embeddings
    if emb_vector is None or len(emb_vector) == 0:
        raise ValueError("Failed to generate valid speaker embedding: vector is empty.")
    if not np.all(np.isfinite(emb_vector)):
        raise ValueError("Failed to generate valid speaker embedding: non-finite values (NaN/Inf) detected.")

    norm = np.linalg.norm(emb_vector)
    if norm > 0:
        emb_vector = emb_vector / norm

    return emb_vector.astype(np.float32)

def calculate_similarity(emb1, emb2):
    """
    Calculate Cosine Similarity between two embedding vectors.
    Supports single vectors or multi-sample enrolled profiles (PART 5 & 7).
    Returns float value between 0.0 and 1.0.
    """
    if emb1 is None or emb2 is None:
        return 0.0

    samples1 = getattr(emb1, 'samples', None)
    samples2 = getattr(emb2, 'samples', None)

    e1 = np.array(emb1, dtype=np.float32).flatten()
    e2 = np.array(emb2, dtype=np.float32).flatten()

    min_dim = min(len(e1), len(e2))
    if min_dim == 0:
        return 0.0

    if len(e1) != len(e2):
        voice_logger.warning(f"Embedding dimension notice: {len(e1)} vs {len(e2)}")
        e1 = e1[:min_dim]
        e2 = e2[:min_dim]

    norm1 = float(np.linalg.norm(e1))
    norm2 = float(np.linalg.norm(e2))
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0

    centroid_sim = float(np.dot(e1, e2) / (norm1 * norm2))
    centroid_sim = float(np.clip(centroid_sim, 0.0, 1.0))
    best_sim = centroid_sim

    # Multi-sample enrolled vectors evaluation with Balanced Multi-Scale Ensemble
    samples = samples1 if samples1 is not None else samples2
    other_vec = e2 if samples1 is not None else e1
    other_norm = norm2 if samples1 is not None else norm1

    if samples and len(samples) >= 2 and other_norm > 0:
        sample_sims = []
        for s in samples:
            s_arr = np.array(s, dtype=np.float32).flatten()
            if len(s_arr) == len(other_vec):
                s_norm = float(np.linalg.norm(s_arr))
                if s_norm > 0:
                    s_sim = float(np.dot(s_arr, other_vec) / (s_norm * other_norm))
                    sample_sims.append(float(np.clip(s_sim, 0.0, 1.0)))
        if sample_sims:
            sorted_sims = sorted(sample_sims, reverse=True)
            best_s = sorted_sims[0]
            top2_s = float(np.mean(sorted_sims[:2]))
            ensemble_sim = 0.40 * centroid_sim + 0.40 * top2_s + 0.20 * best_s
            return float(np.clip(ensemble_sim, 0.0, 1.0))

    if samples and len(samples) == 1 and other_norm > 0:
        s_arr = np.array(samples[0], dtype=np.float32).flatten()
        s_norm = float(np.linalg.norm(s_arr))
        if s_norm > 0 and len(s_arr) == len(other_vec):
            s_sim = float(np.dot(s_arr, other_vec) / (s_norm * other_norm))
            return float(np.clip(0.50 * centroid_sim + 0.50 * s_sim, 0.0, 1.0))

    return float(np.clip(centroid_sim, 0.0, 1.0))

def save_embedding(embedding_array, user_id, samples=None):
    """Save embedding array to voice_embeddings/user_<user_id>.npy and multi-sample profile if present."""
    os.makedirs(Config.EMBEDDING_FOLDER, exist_ok=True)
    filename = f"user_{user_id}.npy"
    file_path = os.path.join(Config.EMBEDDING_FOLDER, filename)
    np.save(file_path, embedding_array)

    if samples is not None and len(samples) > 0:
        profile_path = os.path.join(Config.EMBEDDING_FOLDER, f"user_{user_id}_profile.npz")
        try:
            np.savez_compressed(
                profile_path,
                centroid=np.array(embedding_array, dtype=np.float32),
                samples=np.array(samples, dtype=np.float32)
            )
        except Exception as e:
            voice_logger.warning(f"Notice saving multi-sample profile npz: {e}")

    return file_path

def load_embedding(user_id):
    """Load embedding vector from voice_embeddings/user_<user_id>_profile.npz or user_<user_id>.npy."""
    # 1. Try loading full multi-sample profile from .npz
    profile_path = os.path.join(Config.EMBEDDING_FOLDER, f"user_{user_id}_profile.npz")
    if os.path.exists(profile_path):
        try:
            data = np.load(profile_path, allow_pickle=True)
            if 'centroid' in data and 'samples' in data:
                centroid = data['centroid']
                samples = list(data['samples'])
                return make_cached_embedding(centroid, samples=samples)
        except Exception as e:
            voice_logger.warning(f"Notice loading profile npz {profile_path}: {e}")

    # 2. Check database voice_profiles table if npz wasn't on disk
    try:
        from backend.database import connect_database
        conn = connect_database()
        cursor = conn.cursor()
        cursor.execute("SELECT speechbrain_embedding FROM voice_profiles WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()
        if row and row[0]:
            import json
            sb_data = json.loads(row[0]) if isinstance(row[0], str) else row[0]
            if isinstance(sb_data, dict) and 'centroid' in sb_data and 'samples' in sb_data:
                centroid = np.array(sb_data['centroid'], dtype=np.float32)
                samples = [np.array(s, dtype=np.float32) for s in sb_data['samples']]
                return make_cached_embedding(centroid, samples=samples)
            elif isinstance(sb_data, list):
                return np.array(sb_data, dtype=np.float32)
    except Exception as db_e:
        voice_logger.debug(f"DB voice_profiles load notice for user {user_id}: {db_e}")

    # 3. Fall back to standard .npy file
    filename = f"user_{user_id}.npy"
    file_path = os.path.join(Config.EMBEDDING_FOLDER, filename)

    if not os.path.exists(file_path):
        v_data = load_voice_embedding(user_id)
        if v_data and v_data.get('voice_embedding_path') and os.path.exists(v_data['voice_embedding_path']):
            file_path = v_data['voice_embedding_path']
        else:
            return None

    try:
        return np.load(file_path)
    except Exception as e:
        voice_logger.error(f"Error loading embedding file {file_path}: {e}")
        return None

def enroll_voice(user_id, audio_file_paths):
    """
    Voice Enrollment Workflow:
    1. Processes 5 sample WAV files (3-5 seconds each).
    2. Performs preprocessing (16kHz mono, silence removal, normalization, bandpass filter) ONCE per sample.
    3. Reuses preprocessed audio to extract 13 MFCC + Delta + Delta-Delta features and SpeechBrain embeddings.
    4. Computes averaged voice profile vectors and preserves multi-sample profile.
    5. Saves embedding vector and multi-sample profile to disk and database.
    6. Updates SQLite users table and caches active user profile in memory.
    """
    last_step = "Initialization"
    try:
        if not audio_file_paths or len(audio_file_paths) == 0:
            raise ValueError("At least one voice sample is required for enrollment.")

        # Check User Mapping: Verify user exists in database
        last_step = "User Verification"
        user = get_user_by_id(user_id)
        if not user:
            raise ValueError(f"User ID {user_id} does not exist in database. Cannot create orphan voice profile.")

        print("Recording Started")
        voice_logger.info(f"Starting Voice Enrollment for User ID: {user_id} with {len(audio_file_paths)} sample(s).")
        
        embeddings = []
        mfcc_feature_list = []

        for idx, path in enumerate(audio_file_paths, 1):
            last_step = f"Processing Sample {idx}"
            print("Recording Saved")

            # Ensure audio conversion and format validation
            last_step = f"Audio Conversion Sample {idx}"
            ensure_wav_16k_mono_pcm16(path)

            # Preprocess audio once and reuse for both embedding and MFCC
            last_step = f"Preprocessing Sample {idx}"
            y_prep = preprocess_audio(path, sr=Config.VOICE_SAMPLE_RATE)

            # Audio Quality Gate: validate duration, volume, and clipping
            last_step = f"Quality Validation Sample {idx}"
            is_valid, qual_err = validate_audio_quality(y_prep, sr=Config.VOICE_SAMPLE_RATE, is_enrollment=True)
            if not is_valid:
                raise ValueError(f"Recording {idx} rejected: {qual_err}")

            # Generate SpeechBrain Embedding from preprocessed array
            last_step = f"Generating Embedding Sample {idx}"
            emb = generate_embedding(y_prep)
            embeddings.append(emb)

            # Extract 13 MFCC + Delta + Delta-Delta features from the same preprocessed array
            last_step = f"MFCC Feature Extraction Sample {idx}"
            mfcc_feat = extract_complete_mfcc_vector(y_prep, sr=Config.VOICE_SAMPLE_RATE, n_mfcc=Config.VOICE_N_MFCC)
            mfcc_feature_list.append(mfcc_feat)
            print("MFCC Extracted")

            voice_logger.info(f"User {user_id} Recording {idx}/{len(audio_file_paths)} features extracted successfully.")

        if not embeddings:
            raise RuntimeError(f"Failed to generate speaker embeddings from provided voice samples. Last successful step: {last_step}")

        last_step = "Embedding Fusion"
        avg_embedding = np.mean(embeddings, axis=0)
        avg_norm = np.linalg.norm(avg_embedding)
        if avg_norm > 0:
            avg_embedding = avg_embedding / avg_norm

        avg_mfcc = np.mean(mfcc_feature_list, axis=0) if mfcc_feature_list else None
        if avg_mfcc is not None:
            mfcc_norm = np.linalg.norm(avg_mfcc)
            if mfcc_norm > 0:
                avg_mfcc = avg_mfcc / mfcc_norm

        # Validate fused embeddings
        if avg_embedding is None or len(avg_embedding) == 0 or not np.all(np.isfinite(avg_embedding)):
            raise ValueError("Fused speaker embedding is invalid (empty or contains NaN/Inf).")

        # Database Storage & User Profile Update (Multi-Sample Profile Support)
        last_step = "Saving Profile"
        print("Saving Profile")
        saved_path = save_embedding(avg_embedding, user_id, samples=embeddings)
        save_voice_embedding(user_id, saved_path, sample_count=len(audio_file_paths))
        profile_emb_data = {
            'centroid': avg_embedding.tolist(),
            'samples': [s.tolist() for s in embeddings]
        }
        save_voice_profile(user_id, speechbrain_embedding=profile_emb_data, mfcc_features=avg_mfcc, sample_rate=Config.VOICE_SAMPLE_RATE)
        cache_speaker_embedding(user_id, avg_embedding, samples=embeddings)

        print("Embedding Saved Successfully")
        print("Enrollment Completed")

        # Log successful enrollment into authentication logs
        log_authentication_attempt(user_id, 'ENROLLMENT_SUCCESS', 1.0, device='Enrollment Wizard', duration=0.0)

        voice_logger.info(f"Voice Enrollment Completed for User ID: {user_id} with {len(audio_file_paths)} recordings.")

        return {
            "status": "success",
            "user_id": user_id,
            "embedding_path": saved_path,
            "sample_count": len(audio_file_paths)
        }
    except Exception as e:
        voice_logger.error(f"Voice enrollment failed for User {user_id} at step '{last_step}': {e}\n{traceback.format_exc()}")
        print(f"SpeechBrain Error: Failed at step '{last_step}': {e}")
        raise RuntimeError(f"Failed at step '{last_step}': {e}")

def verify_speaker(user_id, verify_audio_path, threshold=None, device='Web Browser (Microphone)', ip='127.0.0.1'):
    """
    Speaker Verification Workflow:
    1. Loads registered user embedding (from RAM cache, voice_profiles, or disk).
    2. Generates embedding vector for verify_audio_path using unified preprocessing.
    3. Calculates Cosine Similarity score against centroid and multi-sample profile.
    4. Compares similarity score against configurable threshold (default VOICE_MATCH_THRESHOLD).
    5. Logs attempt with duration to authentication_logs.
    6. Updates last_voice_login if verified.
    """
    t_start = time.perf_counter()

    if threshold is None:
        threshold = getattr(Config, 'VOICE_MATCH_THRESHOLD', Config.VOICE_THRESHOLD)

    user_emb = get_cached_speaker_embedding(user_id)
    if user_emb is None:
        voice_logger.warning(f"Verification failed: User {user_id} has no registered voice profile.")
        duration = round(time.perf_counter() - t_start, 4)
        log_authentication_attempt(user_id, 'NO_PROFILE', 0.0, device=device, ip=ip, duration=duration)
        return {
            "authenticated": False,
            "similarity_score": 0.0,
            "threshold": threshold,
            "duration": duration,
            "message": "No voice profile registered for this account."
        }

    try:
        if isinstance(verify_audio_path, str):
            ensure_wav_16k_mono_pcm16(verify_audio_path)

        verify_emb = generate_embedding(verify_audio_path)
        similarity = calculate_similarity(user_emb, verify_emb)
        authenticated = bool(similarity >= threshold)
        duration = round(time.perf_counter() - t_start, 4)

        log_result = 'SUCCESS' if authenticated else 'FAILED'
        log_authentication_attempt(user_id, log_result, similarity, device=device, ip=ip, duration=duration)

        if authenticated:
            update_last_voice_login(user_id)
            voice_logger.info(
                f"Voice Verification SUCCESS | User {user_id} | Score: {similarity:.4f} >= Threshold: {threshold:.4f} | Duration: {duration}s"
            )
        else:
            voice_logger.warning(
                f"Voice Verification FAILED | User {user_id} | Score: {similarity:.4f} < Threshold: {threshold:.4f} | Duration: {duration}s"
            )

        return {
            "authenticated": authenticated,
            "similarity_score": round(similarity, 4),
            "threshold": threshold,
            "duration": duration,
            "message": "Voice verified successfully!" if authenticated else "Voice match failed. Similarity below threshold."
        }
    except Exception as e:
        duration = round(time.perf_counter() - t_start, 4)
        voice_logger.error(f"Error during speaker verification for User {user_id}: {e}\n{traceback.format_exc()}")
        log_authentication_attempt(user_id, 'ERROR', 0.0, device=device, ip=ip, duration=duration)
        return {
            "authenticated": False,
            "similarity_score": 0.0,
            "threshold": threshold,
            "duration": duration,
            "message": f"Verification error: {e}"
        }

def update_adaptive_profile(user_id, live_emb, similarity_score, alpha=0.04):
    """
    Adaptive Voice Profile Learning (Online Biometric Adaptation):
    Smoothly adapts user voice centroid when genuine speaker authenticates with high confidence (>= 0.82).
    Accommodates vocal fatigue, room acoustic changes, and microphone drift using Exponential Moving Average.
    """
    try:
        cached_profile = get_cached_speaker_embedding(user_id)
        if cached_profile is None:
            return False

        old_centroid = np.array(cached_profile, dtype=np.float32).flatten()
        new_emb = np.array(live_emb, dtype=np.float32).flatten()

        if len(old_centroid) != len(new_emb):
            return False

        updated_centroid = (1.0 - alpha) * old_centroid + alpha * new_emb
        norm = float(np.linalg.norm(updated_centroid))
        if norm > 0:
            updated_centroid = updated_centroid / norm

        samples = getattr(cached_profile, 'samples', None)
        cache_speaker_embedding(user_id, updated_centroid, samples=samples)
        voice_logger.info(f"[ADAPTIVE-PROFILE] User {user_id} profile adapted smoothly (Similarity={similarity_score:.4f}, EMA α={alpha})")
        return True
    except Exception as e:
        voice_logger.warning(f"Adaptive profile update notice for user {user_id}: {e}")
        return False

def generate_anti_spoofing_challenge():
    """
    Dynamic Challenge-Response Nonce Generator:
    Generates a randomized phonetically distinct challenge phrase to defend against pre-recorded replay attacks.
    """
    import secrets
    words = ["smart", "classroom", "delta", "echo", "vector", "cloud", "matrix", "shield", "orbit", "solar"]
    w1 = secrets.choice(words)
    w2 = secrets.choice([w for w in words if w != w1])
    num = secrets.randbelow(90) + 10
    return f"{w1} {w2} {num}"

def verify_speaker_audio(user_id, audio_data_or_path, threshold=None):
    """
    Rapid Stage-1 Speaker Verification for Voice Command Security:
    Checks if given audio sample matches active user's cached embedding profile.
    Returns (is_matched, similarity_score, threshold).
    """
    t_start = time.perf_counter()

    if threshold is None:
        threshold = getattr(Config, 'VOICE_COMMAND_AUTH_THRESHOLD', getattr(Config, 'VOICE_MATCH_THRESHOLD', Config.VOICE_THRESHOLD))

    from backend.database import get_user_by_id
    user = get_user_by_id(user_id)
    username = user.get('username', f'user_{user_id}') if user else f'user_{user_id}'

    print(f"Authenticated User: {user_id}")
    print(f"Logged User ID: {user_id}")
    print(f"Username: {username}")
    print("Loading Profile")
    print("Voice Profile Loaded: Checking...")
    user_emb = get_cached_speaker_embedding(user_id)
    if user_emb is None:
        user_emb = load_embedding(user_id)
        if user_emb is not None:
            cache_speaker_embedding(user_id, user_emb)

    profile_exists = user_emb is not None
    sample_count = len(getattr(user_emb, 'samples', [])) if getattr(user_emb, 'samples', None) else (1 if profile_exists else 0)

    print(f"User ID: {user_id}")
    print(f"Profile Exists: {profile_exists}")
    print(f"Embedding Exists: {profile_exists}")
    print(f"Embedding Count: {sample_count}")
    print(f"Embedding Loaded: {profile_exists}")
    print("Embeddings Loaded")

    if user_emb is not None:
        print("Voice Profile Loaded")
        print(f"Embedding Shape: {user_emb.shape}")
        print(f"Embedding Length: {len(user_emb)}")
        print(f"Embedding Data Type: {user_emb.dtype}")
    else:
        voice_logger.warning(f"No speaker embedding found for user {user_id}")
        return False, 0.0, threshold

    print("Recording Audio")
    print("Noise Reduction Applied")
    print("VAD Applied")
    print("Normalization Applied")
    print("Recording Voice...")

    try:
        # Pre-validate audio quality (duration, silence, clipping)
        y_check = audio_data_or_path if isinstance(audio_data_or_path, np.ndarray) else read_wav_file(audio_data_or_path)[0]
        is_qual_valid, qual_msg = validate_audio_quality(y_check, sr=Config.VOICE_SAMPLE_RATE, min_duration=0.35, is_enrollment=False)
        if not is_qual_valid:
            voice_logger.warning(f"[AUTH-QUALITY] User {user_id} rejected due to audio quality: {qual_msg}")
            print(f"Audio Quality Check Failed: {qual_msg}")
            return False, 0.0, threshold

        print("Generating Live Embedding...")
        t_emb_start = time.perf_counter()
        sample_emb = generate_embedding(audio_data_or_path)
        live_emb_ms = (time.perf_counter() - t_emb_start) * 1000.0
        print("Embedding Generated")

        # Multi-sample similarity calculation with Balanced Multi-Scale Ensemble
        sample_scores = []
        samples = getattr(user_emb, 'samples', None)
        e1 = np.array(user_emb, dtype=np.float32).flatten()
        e2 = np.array(sample_emb, dtype=np.float32).flatten()
        norm1 = float(np.linalg.norm(e1))
        norm2 = float(np.linalg.norm(e2))
        centroid_sim = float(np.dot(e1, e2) / (norm1 * norm2)) if (norm1 > 0 and norm2 > 0) else 0.0
        centroid_sim = float(np.clip(centroid_sim, 0.0, 1.0))
        sample_scores.append(round(centroid_sim, 4))

        individual_sims = []
        if samples and len(samples) > 0 and norm2 > 0:
            for s in samples:
                s_arr = np.array(s, dtype=np.float32).flatten()
                s_norm = float(np.linalg.norm(s_arr))
                if s_norm > 0 and len(s_arr) == len(e2):
                    s_sim = float(np.dot(s_arr, e2) / (s_norm * norm2))
                    s_sim = float(np.clip(s_sim, 0.0, 1.0))
                    sample_scores.append(round(s_sim, 4))
                    individual_sims.append(s_sim)

        # Balanced Multi-Scale Ensemble (40% centroid anchor, 40% top-2 avg closest style, 20% peak match)
        # Prevents single outlier false accept while accommodating natural pitch/speed/volume variations.
        if individual_sims and len(individual_sims) >= 2:
            sorted_ind = sorted(individual_sims, reverse=True)
            best_sample_sim = sorted_ind[0]
            top2_avg_sim = float(np.mean(sorted_ind[:2]))
            similarity = float(np.clip(
                0.40 * centroid_sim + 0.40 * top2_avg_sim + 0.20 * best_sample_sim,
                0.0, 1.0
            ))
        elif individual_sims and len(individual_sims) == 1:
            best_sample_sim = individual_sims[0]
            top2_avg_sim = best_sample_sim
            similarity = float(np.clip(0.50 * centroid_sim + 0.50 * best_sample_sim, 0.0, 1.0))
        else:
            best_sample_sim = centroid_sim
            top2_avg_sim = centroid_sim
            similarity = centroid_sim

        is_matched = bool(similarity >= threshold)
        duration = round(time.perf_counter() - t_start, 4)
        total_ms = duration * 1000.0

        print(f"Enrollment Embedding Shape: {user_emb.shape}")
        print(f"Live Embedding Shape: {sample_emb.shape}")
        print(f"Similarity Scores: {sample_scores}")
        print(f"Centroid Score: {centroid_sim:.4f}")
        print(f"Best Sample Score: {best_sample_sim:.4f}")
        print(f"Composite Score: {similarity:.4f}")
        print(f"Threshold: {threshold:.4f}")

        voice_logger.info(
            f"[VOICE-PERF] Action=AUTH_VERIFY | User={user_id} ({username}) | LiveEmbLatency={live_emb_ms:.1f}ms | "
            f"CentroidSim={centroid_sim:.4f} | BestSampleSim={best_sample_sim:.4f} | CompositeSim={similarity:.4f} | "
            f"Threshold={threshold:.4f} | Result={'SUCCESS' if is_matched else 'FAILED'} | TotalLatency={total_ms:.1f}ms"
        )

        if is_matched:
            print("Decision: Speaker Verified")
            print("Executing Command")

            # Online Biometric Adaptation for high-confidence genuine matches
            if similarity >= 0.82:
                try:
                    update_adaptive_profile(user_id, sample_emb, similarity)
                except Exception as adapt_err:
                    voice_logger.debug(f"Adaptive profile update notice: {adapt_err}")

            voice_logger.info(
                f"Speaker Verified | Authenticated User: {user_id} ({username}) | Voice Profile Loaded: True | "
                f"Embedding Shape: {sample_emb.shape} | Audio Duration: {duration}s | "
                f"Noise Reduction Applied: True | VAD Applied: True | Embedding Generated: True | "
                f"Similarity Scores: {sample_scores} | Composite Score: {similarity:.4f} >= Threshold: {threshold:.4f} | Decision: Speaker Verified | Executing Command"
            )
        else:
            print("Decision: Verification Failed")
            print("Verification Failed")
            print("Unauthorized Speaker")
            voice_logger.warning(
                f"Unauthorized Speaker | Authenticated User: {user_id} ({username}) | Voice Profile Loaded: True | "
                f"Embedding Shape: {sample_emb.shape} | Audio Duration: {duration}s | "
                f"Noise Reduction Applied: True | VAD Applied: True | Embedding Generated: True | "
                f"Similarity Scores: {sample_scores} | Composite Score: {similarity:.4f} < Threshold: {threshold:.4f} | Decision: Verification Failed | Unauthorized Speaker"
            )

        log_result = 'COMMAND_AUTH_SUCCESS' if is_matched else 'COMMAND_AUTH_FAILED'
        log_authentication_attempt(user_id, log_result, similarity, device='Voice Command Listener', ip='127.0.0.1', duration=duration)

        return is_matched, round(similarity, 4), threshold
    except Exception as e:
        voice_logger.error(f"Error verifying command speaker audio for User {user_id}: {e}\n{traceback.format_exc()}")
        return False, 0.0, threshold

def retrain_voice(user_id, audio_file_paths):
    """Re-enroll user voice profile with updated audio samples."""
    voice_logger.info(f"Retraining Voice Profile for User ID: {user_id}")
    return enroll_voice(user_id, audio_file_paths)

