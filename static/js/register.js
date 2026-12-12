/**
 * Registration Wizard & 3-Sample Guided Voice Enrollment Client Module
 */

document.addEventListener('DOMContentLoaded', () => {
  const registerForm = document.getElementById('registerForm');
  if (!registerForm) return;

  const regStep1 = document.getElementById('regStep1');
  const regStep2 = document.getElementById('regStep2');
  const goToStep2Btn = document.getElementById('goToStep2Btn');
  const backToStep1Btn = document.getElementById('backToStep1Btn');
  const completeRegistrationBtn = document.getElementById('completeRegistrationBtn');

  const regStepTitle = document.getElementById('regStepTitle');
  const regStepSubtitle = document.getElementById('regStepSubtitle');
  const regWizardBadge = document.getElementById('regWizardBadge');

  const passwordInput = document.getElementById('password');
  const confirmPasswordInput = document.getElementById('confirmPassword');
  const passwordError = document.getElementById('passwordMismatchError');

  const regPromptSentence = document.getElementById('regPromptSentence');
  const regVoiceStatusText = document.getElementById('regVoiceStatusText');
  const regRecordSampleBtn = document.getElementById('regRecordSampleBtn');
  const regSampleBadge = document.getElementById('regSampleBadge');

  const sample1Status = document.getElementById('sample1Status');
  const sample2Status = document.getElementById('sample2Status');
  const sample3Status = document.getElementById('sample3Status');
  const sample4Status = document.getElementById('sample4Status');
  const sample5Status = document.getElementById('sample5Status');
  const sampleStatusBadges = [sample1Status, sample2Status, sample3Status, sample4Status, sample5Status];

  const PROMPT_SENTENCES = [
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

  const TOTAL_SAMPLES = 5;
  let currentSampleIdx = 1;
  const recordedVoiceBlobs = [];

  function validatePasswordComplexity(pw) {
    if (pw.length < 8) return "Password must be at least 8 characters long.";
    if (!/[A-Z]/.test(pw)) return "Password must contain at least one uppercase letter.";
    if (!/[a-z]/.test(pw)) return "Password must contain at least one lowercase letter.";
    if (!/[0-9]/.test(pw)) return "Password must contain at least one number.";
    if (!/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(pw)) return "Password must contain at least one special character.";
    return null;
  }

  function validateStep1() {
    let isValid = true;

    const requiredInputs = regStep1.querySelectorAll('[required]');
    requiredInputs.forEach(input => {
      if (!input.value.trim()) {
        input.classList.add('is-invalid');
        isValid = false;
      } else {
        input.classList.remove('is-invalid');
      }
    });

    const complexityError = validatePasswordComplexity(passwordInput.value);
    if (complexityError) {
      passwordInput.classList.add('is-invalid');
      isValid = false;
    } else {
      passwordInput.classList.remove('is-invalid');
    }

    if (passwordInput.value !== confirmPasswordInput.value) {
      confirmPasswordInput.classList.add('is-invalid');
      if (passwordError) passwordError.classList.remove('d-none');
      isValid = false;
    } else {
      confirmPasswordInput.classList.remove('is-invalid');
      if (passwordError) passwordError.classList.add('d-none');
    }

    return isValid;
  }

  // Next Step Button
  if (goToStep2Btn) {
    goToStep2Btn.addEventListener('click', () => {
      if (!validateStep1()) return;

      regStep1.classList.add('d-none');
      regStep2.classList.remove('d-none');

      if (regStepTitle) regStepTitle.textContent = "Voice Biometrics Enrollment";
      if (regStepSubtitle) regStepSubtitle.textContent = "Record 5 short voice samples (3–5s each) to build your unique voice profile";
      if (regWizardBadge) {
        regWizardBadge.textContent = "Step 2 of 2";
        regWizardBadge.className = "badge bg-info text-dark fs-7 px-3 py-2 rounded-pill";
      }

      updatePromptUI();
    });
  }

  // Back Button
  if (backToStep1Btn) {
    backToStep1Btn.addEventListener('click', () => {
      regStep2.classList.add('d-none');
      regStep1.classList.remove('d-none');

      if (regStepTitle) regStepTitle.textContent = "Create Account";
      if (regStepSubtitle) regStepSubtitle.textContent = "Fill in your information to join the platform";
      if (regWizardBadge) {
        regWizardBadge.textContent = "Step 1 of 2";
        regWizardBadge.className = "badge bg-primary fs-7 px-3 py-2 rounded-pill";
      }
    });
  }

  function updatePromptUI() {
    if (currentSampleIdx <= TOTAL_SAMPLES) {
      const currentItem = PROMPT_SENTENCES[currentSampleIdx - 1];
      if (regSampleBadge) regSampleBadge.textContent = `Recording ${currentSampleIdx}/${TOTAL_SAMPLES}`;
      if (regPromptSentence) regPromptSentence.textContent = `"${currentItem.text}"`;
      if (regVoiceStatusText) {
        regVoiceStatusText.innerHTML = `<span class="text-primary fw-semibold"><i class="bi bi-info-circle me-1"></i>${currentItem.tip}</span>`;
      }
      if (regRecordSampleBtn) {
        regRecordSampleBtn.disabled = false;
        regRecordSampleBtn.innerHTML = `<i class="bi bi-mic-fill fs-2"></i>`;
      }
    }
  }

  // Record Voice Sample Button
  if (regRecordSampleBtn) {
    regRecordSampleBtn.addEventListener('click', async () => {
      if (currentSampleIdx > TOTAL_SAMPLES) return;

      regRecordSampleBtn.disabled = true;
      regVoiceStatusText.innerHTML = `<span class="text-primary fw-bold"><i class="bi bi-record-circle-fill text-danger me-1"></i> Recording ${currentSampleIdx}/${TOTAL_SAMPLES}... Speak now!</span>`;

      try {
        if (!window.voiceAuthManager) {
          throw new Error("Voice Auth Manager module not initialized.");
        }

        // Record for 4 seconds (within 3-5 seconds range)
        const audioBlob = await window.voiceAuthManager.startRecording(4, (secLeft) => {
          regVoiceStatusText.innerHTML = `<span class="text-primary fw-bold"><i class="bi bi-record-circle-fill text-danger me-1"></i> Recording ${currentSampleIdx}/${TOTAL_SAMPLES} (${secLeft}s remaining)...</span>`;
        });

        recordedVoiceBlobs.push(audioBlob);

        // Update badge indicator
        const currentBadge = sampleStatusBadges[currentSampleIdx - 1];
        if (currentBadge) {
          currentBadge.className = "badge bg-success";
          currentBadge.innerHTML = `<i class="bi bi-check-circle-fill me-1"></i> Recording ${currentSampleIdx}/${TOTAL_SAMPLES}`;
        }

        if (currentSampleIdx < TOTAL_SAMPLES) {
          currentSampleIdx++;
          updatePromptUI();
        } else {
          currentSampleIdx = TOTAL_SAMPLES + 1;
          if (regSampleBadge) regSampleBadge.textContent = "Completed";
          if (regPromptSentence) regPromptSentence.textContent = `"All 5 voice samples captured! Click Complete Registration."`;
          if (regVoiceStatusText) {
            regVoiceStatusText.innerHTML = `<span class="text-success fw-bold"><i class="bi bi-check-all me-1"></i> 5/5 voice samples ready. Click Complete Registration to generate your voice profile.</span>`;
          }
          if (completeRegistrationBtn) {
            completeRegistrationBtn.className = "btn btn-success flex-grow-1 py-2 fw-bold shadow-sm";
          }
        }

      } catch (err) {
        console.error("Voice recording error:", err);
        regVoiceStatusText.innerHTML = `<span class="text-danger">Recording failed: ${err.message}</span>`;
        regRecordSampleBtn.disabled = false;
      }
    });
  }

  // Final Form Submission Handler
  registerForm.addEventListener('submit', async (event) => {
    event.preventDefault();

    if (!validateStep1()) {
      regStep2.classList.add('d-none');
      regStep1.classList.remove('d-none');
      return;
    }

    if (recordedVoiceBlobs.length < TOTAL_SAMPLES) {
      alert(`Please record all ${TOTAL_SAMPLES} voice samples before completing registration.`);
      return;
    }

    const formData = new FormData(registerForm);
    formData.append('is_ajax', 'true');

    // Append 5 recorded voice samples
    recordedVoiceBlobs.forEach((blob, idx) => {
      formData.append(`sample_${idx + 1}`, window.voiceAuthManager.blobToFile(blob, `sample_${idx + 1}.wav`));
    });

    if (completeRegistrationBtn) {
      completeRegistrationBtn.disabled = true;
      completeRegistrationBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span> Creating Voice Profile...`;
    }
    if (regVoiceStatusText) {
      regVoiceStatusText.innerHTML = `<span class="text-info fw-bold"><i class="bi bi-cpu me-1"></i> Preprocessing audio & creating voice profile...</span>`;
    }

    try {
      const response = await fetch(registerForm.action, {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        body: formData
      });

      let data;
      const contentType = response.headers.get('content-type') || '';
      if (contentType.includes('application/json')) {
        data = await response.json();
      } else {
        const text = await response.text();
        if (response.redirected && response.url) {
          window.location.href = response.url;
          return;
        }
        // Extract flash error message from HTML response if available
        const parser = new DOMParser();
        const doc = parser.parseFromString(text, 'text/html');
        const alertBox = doc.querySelector('.alert');
        const extractedMsg = alertBox ? alertBox.textContent.trim() : "Server returned an unexpected response. Please check your credentials and try again.";
        data = { success: false, message: extractedMsg };
      }

      if (data.success) {
        if (regVoiceStatusText) {
          regVoiceStatusText.innerHTML = `<span class="text-success fw-bold"><i class="bi bi-check-circle-fill me-1"></i> Completed! ${data.message}</span>`;
        }
        setTimeout(() => {
          window.location.href = data.redirect_url || '/login';
        }, 1200);
      } else {
        const errorMsg = data.message || "Failed to create account.";
        alert("Registration Notice: " + errorMsg);
        if (regVoiceStatusText) {
          regVoiceStatusText.innerHTML = `<span class="text-danger fw-bold"><i class="bi bi-exclamation-triangle-fill me-1"></i> ${errorMsg}</span>`;
        }
        if (completeRegistrationBtn) {
          completeRegistrationBtn.disabled = false;
          completeRegistrationBtn.innerHTML = `<i class="bi bi-check-circle-fill me-1"></i> Complete Registration`;
        }
        // If the error pertains to credentials, switch back to Step 1 so the user can easily correct it without losing recordings
        if (regStep1 && regStep2 && (errorMsg.includes('Username') || errorMsg.includes('Email') || errorMsg.includes('Password') || errorMsg.includes('fields'))) {
          regStep2.classList.add('d-none');
          regStep1.classList.remove('d-none');
          if (regStepTitle) regStepTitle.textContent = "Create Account";
          if (regStepSubtitle) regStepSubtitle.textContent = errorMsg;
          if (regWizardBadge) {
            regWizardBadge.textContent = "Step 1 of 2";
            regWizardBadge.className = "badge bg-danger fs-7 px-3 py-2 rounded-pill";
          }
        }
      }
    } catch (err) {
      console.error("Submission error:", err);
      alert("Registration request failed: " + err.message);
      if (completeRegistrationBtn) {
        completeRegistrationBtn.disabled = false;
        completeRegistrationBtn.innerHTML = `<i class="bi bi-check-circle-fill me-1"></i> Complete Registration`;
      }
    }
  });
});
