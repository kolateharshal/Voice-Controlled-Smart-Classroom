/**
 * Voice Biometrics & Recording Client Module - Phase 3
 * Handles Web Audio API MediaRecorder, 5-sample Enrollment, and Verification.
 */

class VoiceAuthManager {
  constructor() {
    this.mediaRecorder = null;
    this.audioChunks = [];
    this.stream = null;
    this.isRecording = false;
    this.sampleCount = 5;
    this.enrolledSamples = [];
  }

  /**
   * Request microphone permission from user with multi-stage fallback and external device support.
   */
  async requestMicrophone() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      alert("Audio recording is not supported in this browser.");
      return false;
    }

    const selectedDeviceId = localStorage.getItem('voice_selected_audio_device') || 'default';
    const isDefault = !selectedDeviceId || selectedDeviceId === 'default';

    // Strategy 1: Ideal device + gentle DSP
    try {
      const constraints1 = {
        audio: {
          channelCount: { ideal: 1 },
          echoCancellation: { ideal: true },
          noiseSuppression: { ideal: true },
          autoGainControl: { ideal: true }
        }
      };
      if (!isDefault) {
        constraints1.audio.deviceId = { ideal: selectedDeviceId };
      }
      this.stream = await navigator.mediaDevices.getUserMedia(constraints1);
      return true;
    } catch (e1) {
      console.warn("[VOICE AUTH] Strategy 1 failed, trying relaxed constraints:", e1);
    }

    // Strategy 2: Relaxed device constraints (vital for Bluetooth AirPods / Headsets / External USB mics)
    try {
      const constraints2 = isDefault ? { audio: true } : { audio: { deviceId: { ideal: selectedDeviceId } } };
      this.stream = await navigator.mediaDevices.getUserMedia(constraints2);
      return true;
    } catch (e2) {
      console.warn("[VOICE AUTH] Strategy 2 failed, falling back to basic audio:", e2);
    }

    // Strategy 3: Pure audio fallback
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      return true;
    } catch (err) {
      console.error("Microphone access error on all fallback strategies:", err);
      alert("Microphone access failed. Please ensure your microphone or external headset is connected and browser permissions are granted.");
      return false;
    }
  }

  /**
   * Resample Float32 audio buffer from fromRate to toRate.
   */
  resampleAudio(buffer, fromRate, toRate) {
    if (fromRate === toRate || !buffer || buffer.length === 0) {
      return buffer;
    }
    const ratio = fromRate / toRate;
    const newLength = Math.round(buffer.length / ratio);
    const result = new Float32Array(newLength);
    for (let i = 0; i < newLength; i++) {
      const pos = i * ratio;
      const idx = Math.floor(pos);
      const frac = pos - idx;
      const nextIdx = Math.min(idx + 1, buffer.length - 1);
      result[i] = buffer[idx] * (1 - frac) + buffer[nextIdx] * frac;
    }
    return result;
  }

  /**
   * Encode Float32 PCM samples into standard 16-bit Mono 16000Hz RIFF WAV Blob.
   */
  encodeWAV(samples, sampleRate = 16000) {
    const numChannels = 1;
    const bytesPerSample = 2; // 16-bit PCM
    const blockAlign = numChannels * bytesPerSample;
    const byteRate = sampleRate * blockAlign;
    const dataSize = samples.length * bytesPerSample;
    const buffer = new ArrayBuffer(44 + dataSize);
    const view = new DataView(buffer);

    // RIFF identifier
    this.writeString(view, 0, 'RIFF');
    // RIFF chunk length: 36 + SubChunk2Size
    view.setUint32(4, 36 + dataSize, true);
    // RIFF type
    this.writeString(view, 8, 'WAVE');

    // fmt sub-chunk
    this.writeString(view, 12, 'fmt ');
    view.setUint32(16, 16, true);             // Subchunk1Size (16 for PCM)
    view.setUint16(20, 1, true);              // AudioFormat (1 for PCM)
    view.setUint16(22, numChannels, true);    // NumChannels (1 = Mono)
    view.setUint32(24, sampleRate, true);     // SampleRate (16000)
    view.setUint32(28, byteRate, true);       // ByteRate
    view.setUint16(32, blockAlign, true);     // BlockAlign
    view.setUint16(34, 16, true);             // BitsPerSample (16-bit)

    // data sub-chunk
    this.writeString(view, 36, 'data');
    view.setUint32(40, dataSize, true);

    // Write 16-bit PCM samples
    let offset = 44;
    for (let i = 0; i < samples.length; i++, offset += 2) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }

    return new Blob([view], { type: 'audio/wav' });
  }

  writeString(view, offset, string) {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  }

  /**
   * Start recording audio for specified duration (in seconds).
   * Generates genuine 16kHz Mono 16-bit PCM WAV.
   */
  async startRecording(durationSeconds = 4, onProgressCallback = null) {
    if (!this.stream || !this.stream.active) {
      const granted = await this.requestMicrophone();
      if (!granted) return null;
    }

    // Primary: Web Audio API for 16kHz Mono PCM 16-bit WAV
    try {
      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      if (AudioCtxClass) {
        const audioCtx = new AudioCtxClass();
        const source = audioCtx.createMediaStreamSource(this.stream);
        const processor = audioCtx.createScriptProcessor(4096, 1, 1);
        const sampleRate = audioCtx.sampleRate;
        const recordedChunks = [];

        processor.onaudioprocess = (e) => {
          if (!this.isRecording) return;
          const inputData = e.inputBuffer.getChannelData(0);
          recordedChunks.push(new Float32Array(inputData));
        };

        source.connect(processor);
        processor.connect(audioCtx.destination);
        this.isRecording = true;

        return new Promise((resolve) => {
          let remaining = durationSeconds;
          if (onProgressCallback) onProgressCallback(remaining);

          const interval = setInterval(() => {
            remaining--;
            if (onProgressCallback) onProgressCallback(remaining);

            if (remaining <= 0) {
              clearInterval(interval);
              this.isRecording = false;

              try {
                processor.disconnect();
                source.disconnect();
                audioCtx.close();
              } catch (cleanupErr) {
                console.warn("Audio context cleanup warning:", cleanupErr);
              }

              // Combine all chunks into one Float32Array
              let totalLength = 0;
              for (let i = 0; i < recordedChunks.length; i++) {
                totalLength += recordedChunks[i].length;
              }
              const merged = new Float32Array(totalLength);
              let curOffset = 0;
              for (let i = 0; i < recordedChunks.length; i++) {
                merged.set(recordedChunks[i], curOffset);
                curOffset += recordedChunks[i].length;
              }

              // Resample to 16000 Hz if sampleRate is 44100 or 48000
              const resampled = this.resampleAudio(merged, sampleRate, 16000);
              const wavBlob = this.encodeWAV(resampled, 16000);
              resolve(wavBlob);
            }
          }, 1000);
        });
      }
    } catch (ctxErr) {
      console.warn("Web Audio API processor failed, using MediaRecorder fallback:", ctxErr);
    }

    // Fallback: MediaRecorder
    this.audioChunks = [];
    const mimeType = (typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported('audio/webm')) ? 'audio/webm' : '';
    this.mediaRecorder = mimeType ? new MediaRecorder(this.stream, { mimeType }) : new MediaRecorder(this.stream);

    this.mediaRecorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        this.audioChunks.push(event.data);
      }
    };

    return new Promise((resolve) => {
      this.mediaRecorder.onstop = () => {
        const audioBlob = new Blob(this.audioChunks, { type: 'audio/wav' });
        resolve(audioBlob);
      };

      this.mediaRecorder.start();
      this.isRecording = true;

      let remaining = durationSeconds;
      if (onProgressCallback) onProgressCallback(remaining);

      const interval = setInterval(() => {
        remaining--;
        if (onProgressCallback) onProgressCallback(remaining);
        if (remaining <= 0) {
          clearInterval(interval);
          if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
            this.mediaRecorder.stop();
            this.isRecording = false;
          }
        }
      }, 1000);
    });
  }

  /**
   * Stop active recording stream.
   */
  stopStream() {
    if (this.stream) {
      this.stream.getTracks().forEach(track => track.stop());
      this.stream = null;
    }
  }

  /**
   * Convert WebM/OGG Blob to WAV File for Backend Librosa Compatibility.
   */
  blobToFile(blob, filename = 'voice_sample.wav') {
    return new File([blob], filename, { type: 'audio/wav' });
  }
}

// Global instance
window.voiceAuthManager = new VoiceAuthManager();

document.addEventListener('DOMContentLoaded', () => {

  // 1. Voice Verification Modal Trigger (on Login screen)
  const voiceVerifyModalElement = document.getElementById('voiceVerifyModal');
  if (voiceVerifyModalElement) {
    const voiceVerifyModal = new bootstrap.Modal(voiceVerifyModalElement);
    const startVerifyBtn = document.getElementById('startVerifyRecordBtn');
    const verifyStatusText = document.getElementById('verifyStatusText');
    const verifyProgressRing = document.getElementById('verifyProgressRing');
    const verifyRetryBadge = document.getElementById('verifyRetryBadge');

    if (startVerifyBtn) {
      startVerifyBtn.addEventListener('click', async () => {
        startVerifyBtn.disabled = true;
        verifyStatusText.innerHTML = '<span class="text-primary fw-bold"><i class="bi bi-mic-fill text-danger pulse me-1"></i> Listening... Please speak the phrase clearly!</span>';
        
        try {
          const audioBlob = await window.voiceAuthManager.startRecording(4, (secondsLeft) => {
            if (verifyProgressRing) verifyProgressRing.textContent = `${secondsLeft}s`;
            verifyStatusText.innerHTML = `<span class="text-primary fw-bold"><i class="bi bi-soundwave text-danger me-1"></i> Listening... (${secondsLeft}s remaining)</span>`;
          });

          verifyStatusText.innerHTML = '<span class="text-info fw-bold"><i class="bi bi-cpu-fill me-1"></i> Authenticating... Verifying SpeechBrain & MFCC biometrics</span>';
          if (verifyProgressRing) verifyProgressRing.textContent = "...";

          const formData = new FormData();
          formData.append('audio_file', window.voiceAuthManager.blobToFile(audioBlob, 'verify.wav'));

          const response = await fetch('/voice/verify', {
            method: 'POST',
            body: formData
          });

          const data = await response.json();

          if (data.success) {
            verifyStatusText.innerHTML = `
              <div class="alert alert-success border-success p-2.5 rounded-3 mb-0 text-start shadow-sm">
                <div class="fw-bold text-success mb-1"><i class="bi bi-shield-check me-1"></i> Authentication Successful</div>
                <div class="small text-secondary">Similarity Score: <strong class="text-dark font-monospace">${data.similarity_score}</strong> (Threshold: ${data.threshold || 0.68})</div>
                <div class="small text-muted mt-0.5">Redirecting to Dashboard...</div>
              </div>
            `;
            sessionStorage.setItem('voiceVerified', 'true');
            sessionStorage.setItem('voiceAutoStart', 'true');
            setTimeout(() => {
              window.location.href = data.redirect_url || '/dashboard';
            }, 1200);
          } else {
            sessionStorage.setItem('voiceVerified', 'false');
            if (data.max_retries) {
              verifyStatusText.innerHTML = `
                <div class="alert alert-danger border-danger p-2.5 rounded-3 mb-0 text-start shadow-sm">
                  <div class="fw-bold text-danger mb-1"><i class="bi bi-shield-x me-1"></i> Authentication Failed</div>
                  <div class="small text-secondary">${data.message}</div>
                </div>
              `;
              setTimeout(() => {
                window.location.href = data.redirect_url || '/login';
              }, 1800);
            } else {
              verifyStatusText.innerHTML = `
                <div class="alert alert-danger border-danger p-2.5 rounded-3 mb-0 text-start shadow-sm">
                  <div class="fw-bold text-danger mb-1"><i class="bi bi-shield-x me-1"></i> Authentication Failed</div>
                  <div class="small text-secondary">Similarity Score: <strong class="text-dark font-monospace">${data.similarity_score !== undefined ? data.similarity_score : '0.0'}</strong> (Below Threshold ${data.threshold || 0.68})</div>
                  <div class="small text-muted mt-0.5">${data.message || 'Please speak clearly and try again.'}</div>
                </div>
              `;
              if (verifyRetryBadge) {
                verifyRetryBadge.textContent = `Attempt ${data.retry_count} of 3`;
              }
              startVerifyBtn.disabled = false;
            }
          }
        } catch (err) {
          console.error("Verification recording error:", err);
          verifyStatusText.innerHTML = `<span class="text-danger fw-semibold">Recording error: ${err.message}</span>`;
          startVerifyBtn.disabled = false;
        }
      });
    }
  }

  // 2. Voice Enrollment / Retraining Modal Flow (5 Sentences Guided Enrollment)
  const voiceEnrollModalElement = document.getElementById('voiceEnrollModal');
  if (voiceEnrollModalElement) {
    const enrollRecordBtn = document.getElementById('enrollRecordBtn');
    const enrollStatusText = document.getElementById('enrollStatusText');
    const sampleStepBadge = document.getElementById('sampleStepBadge');
    const enrollSentenceText = document.getElementById('enrollSentenceText');
    
    const ENROLLMENT_SENTENCES = [
      {
        text: "Hello, I am setting up my Smart Classroom voice profile.",
        tip: "Sample 1/5: Speak naturally at your normal conversational pace."
      },
      {
        text: "Open compiler, run Python code, and switch slides.",
        tip: "Sample 2/5: Speak crisply like giving a direct classroom command."
      },
      {
        text: "Can the AI assistant debug my code and show notes?",
        tip: "Sample 3/5: Speak with natural questioning intonation (slightly higher pitch)."
      },
      {
        text: "Voice authentication secures the classroom compiler and whiteboard.",
        tip: "Sample 4/5: Speak in a calm, steady, and relaxed tone."
      },
      {
        text: "I authorize voice commands for my personalized profile.",
        tip: "Sample 5/5: Speak clearly and confidently to finish your enrollment."
      }
    ];

    const TOTAL_ENROLL_SAMPLES = 5;
    let samplesList = [];
    let currentSampleIdx = 1;

    const updateEnrollmentUI = () => {
      if (currentSampleIdx <= TOTAL_ENROLL_SAMPLES) {
        const currentItem = ENROLLMENT_SENTENCES[currentSampleIdx - 1];
        if (sampleStepBadge) {
          sampleStepBadge.textContent = `Recording ${currentSampleIdx}/${TOTAL_ENROLL_SAMPLES}`;
          sampleStepBadge.className = 'badge bg-primary fs-6 px-3 py-2 rounded-pill';
        }
        if (enrollSentenceText) {
          enrollSentenceText.innerHTML = `"${currentItem.text}"`;
        }
        if (enrollRecordBtn) {
          enrollRecordBtn.disabled = false;
          enrollRecordBtn.innerHTML = `<i class="bi bi-record-circle-fill me-2"></i> Record Sample ${currentSampleIdx} of ${TOTAL_ENROLL_SAMPLES}`;
        }
        if (enrollStatusText) {
          enrollStatusText.innerHTML = `<span class="text-primary fw-semibold"><i class="bi bi-info-circle me-1"></i>${currentItem.tip}</span>`;
        }
      }
    };

    // Reset flow when modal is opened
    voiceEnrollModalElement.addEventListener('show.bs.modal', () => {
      samplesList = [];
      currentSampleIdx = 1;
      updateEnrollmentUI();
    });

    if (enrollRecordBtn) {
      enrollRecordBtn.addEventListener('click', async () => {
        if (currentSampleIdx > TOTAL_ENROLL_SAMPLES) return;

        enrollRecordBtn.disabled = true;
        enrollStatusText.innerHTML = `<span class="text-primary fw-bold"><i class="bi bi-record-circle text-danger me-1"></i> Recording ${currentSampleIdx}/${TOTAL_ENROLL_SAMPLES} (4s)... Speak now!</span>`;

        try {
          const audioBlob = await window.voiceAuthManager.startRecording(4, (sec) => {
            enrollStatusText.innerHTML = `<span class="text-primary fw-bold"><i class="bi bi-record-circle text-danger me-1"></i> Recording ${currentSampleIdx}/${TOTAL_ENROLL_SAMPLES} (${sec}s remaining)...</span>`;
          });

          samplesList.push(window.voiceAuthManager.blobToFile(audioBlob, `sample_${currentSampleIdx}.wav`));

          if (currentSampleIdx < TOTAL_ENROLL_SAMPLES) {
            currentSampleIdx++;
            updateEnrollmentUI();
            enrollStatusText.innerHTML = `<span class="text-success"><i class="bi bi-check-circle me-1"></i> Recording ${currentSampleIdx - 1} captured! Read Sentence ${currentSampleIdx} next.</span>`;
          } else {
            // All 5 samples captured -> Submit to /voice/enroll
            if (sampleStepBadge) {
              sampleStepBadge.textContent = "Creating Voice Profile...";
              sampleStepBadge.className = 'badge bg-info text-dark fs-6 px-3 py-2 rounded-pill';
            }
            enrollStatusText.innerHTML = `<span class="text-info"><i class="bi bi-cpu me-1"></i> Preprocessing audio & generating SpeechBrain embeddings from 5 samples...</span>`;
            enrollRecordBtn.disabled = true;
            enrollRecordBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span> Processing...`;

            const formData = new FormData();
            samplesList.forEach((file, index) => {
              formData.append(`sample_${index + 1}`, file);
            });

            const response = await fetch('/voice/enroll', {
              method: 'POST',
              body: formData
            });

            const data = await response.json();

            if (data.success) {
              sessionStorage.setItem('voiceVerified', 'true');
              if (sampleStepBadge) {
                sampleStepBadge.textContent = "Completed";
                sampleStepBadge.className = 'badge bg-success fs-6 px-3 py-2 rounded-pill';
              }
              enrollStatusText.innerHTML = `<span class="text-success fw-bold"><i class="bi bi-check-all me-1"></i> ${data.message || 'Voice Profile Created Successfully!'}</span>`;
              setTimeout(() => {
                window.location.reload();
              }, 1200);
            } else {
              enrollStatusText.innerHTML = `<span class="text-danger"><i class="bi bi-exclamation-triangle me-1"></i> ${data.message}</span>`;
              enrollRecordBtn.disabled = false;
              enrollRecordBtn.innerHTML = `<i class="bi bi-arrow-repeat me-1"></i> Retry Recording ${TOTAL_ENROLL_SAMPLES}`;
            }
          }

        } catch (err) {
          console.error("Enrollment recording error:", err);
          enrollStatusText.innerHTML = `<span class="text-danger">Recording failed: ${err.message}</span>`;
          enrollRecordBtn.disabled = false;
        }
      });
    }
  }

  // 3. Delete Voice Profile Handler
  const deleteVoiceBtn = document.getElementById('deleteVoiceBtn');
  if (deleteVoiceBtn) {
    deleteVoiceBtn.addEventListener('click', async () => {
      if (!confirm("Are you sure you want to delete your voice biometrics profile?")) return;

      try {
        const response = await fetch('/voice/delete', { method: 'POST' });
        const data = await response.json();

        if (data.success) {
          alert(data.message);
          window.location.reload();
        } else {
          alert("Error: " + data.message);
        }
      } catch (err) {
        alert("Failed to delete voice profile: " + err);
      }
    });
  }

  // 4. Standalone Audio Device Selector Manager (for Register & Profile pages)
  async function initAuthAudioDeviceSelectors() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const audioInputs = devices.filter(d => d.kind === 'audioinput');
      const selects = document.querySelectorAll('.sc-mic-device-select');
      const savedDevice = localStorage.getItem('voice_selected_audio_device') || 'default';

      selects.forEach(select => {
        select.innerHTML = '';
        const defaultOpt = document.createElement('option');
        defaultOpt.value = 'default';
        defaultOpt.textContent = '🎙️ System Default';
        select.appendChild(defaultOpt);

        audioInputs.forEach((dev, idx) => {
          if (!dev.deviceId || dev.deviceId === 'default') return;
          const opt = document.createElement('option');
          opt.value = dev.deviceId;
          const label = dev.label || `Microphone ${idx + 1}`;
          const isExternal = /(bluetooth|airpod|bud|headset|wireless|usb|external)/i.test(label);
          opt.textContent = (isExternal ? '🎧 ' : '🎤 ') + label;
          select.appendChild(opt);
        });

        const exists = Array.from(select.options).some(o => o.value === savedDevice);
        select.value = exists ? savedDevice : 'default';

        if (!select.__boundAuthChange) {
          select.__boundAuthChange = true;
          select.addEventListener('change', (e) => {
            localStorage.setItem('voice_selected_audio_device', e.target.value);
            document.querySelectorAll('.sc-mic-device-select').forEach(s => s.value = e.target.value);
          });
        }
      });
    } catch (e) {
      console.warn("[VOICE AUTH] Device enumeration warning:", e);
    }
  }

  initAuthAudioDeviceSelectors();
  if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
    navigator.mediaDevices.addEventListener('devicechange', () => {
      initAuthAudioDeviceSelectors();
    });
  }

});
