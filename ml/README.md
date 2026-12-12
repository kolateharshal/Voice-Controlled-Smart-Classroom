# Offline ML Intent Classification Module

## 1. Overview
This module provides an offline, low-latency ($< 5\text{ ms}$) natural language intent classification engine for the Voice-Controlled Smart Classroom platform. It uses a **TF-IDF Vectorizer + Multinomial Logistic Regression** model trained on educational classroom and coding workspace voice commands.

It operates seamlessly between **Vosk Offline Speech Recognition** and the **Context-Aware Command Router**:
```
Microphone ──> Vosk ASR ──> Recognized Text ──> ML Intent Classifier ──> Context-Aware Router ──> Action Execution
                                                          │ (if confidence < 0.55)
                                                          └──> Rule-Based Matcher (Fallback)
```

---

## 2. Directory Structure
```
ml/
├── dataset/
│   └── intent_dataset.csv          # Training dataset (text, intent, module)
├── model/
│   ├── intent_classifier.pkl       # Trained Logistic Regression model
│   ├── tfidf_vectorizer.pkl        # Fitted TF-IDF N-gram vectorizer
│   └── model_metadata.json         # Versioning, metrics & hyperparameters
├── config.py                       # Configuration paths & hyperparameters
├── preprocess.py                   # Clean text pipeline (preserves symbols & numbers)
├── train_model.py                  # Offline training & evaluation script
├── predict.py                      # Thread-safe in-memory singleton inference API
├── requirements.txt                # ML package dependencies
└── README.md                       # Documentation
```

---

## 3. Preprocessing & Feature Extraction
- **Preprocessing (`preprocess.py`)**:
  - Converts text to lowercase and normalizes whitespace.
  - Preserves programming symbols (`+`, `-`, `*`, `/`, `=`, `(`, `)`, `{`, `}`, `[`, `]`, `;`, `:`, `<`, `>`, `_`, `#`, `.`, `!`).
  - Preserves digits and numbers.
  - Omits stemming/lemmatization to prevent destroying exact programming syntax tokens.
- **TF-IDF Vectorizer**:
  - `ngram_range=(1, 2)`: Captures single words and bigrams (e.g. `next slide`, `run code`, `pen mode`).
  - `sublinear_tf=True`: Dampens the effect of repetitive words.
  - `strip_accents='unicode'`.

---

## 4. Model Architecture & Hyperparameters
- **Classifier**: `LogisticRegression(solver='lbfgs', max_iter=2000, C=5.0, random_state=42)`
- **Confidence Threshold**: $0.55$
  - If prediction probability $\ge 0.55$: Returns the predicted intent.
  - If prediction probability $< 0.55$: Returns `UNKNOWN`, triggering immediate rule-based router fallback.

---

## 5. How to Retrain the Model
To retrain the model after modifying or adding new utterances in `ml/dataset/intent_dataset.csv`:
```powershell
& "d:\version 1\final year project\Voice-Controlled-Smart-Classroom\.venv\Scripts\python.exe" ml/train_model.py
```

---

## 6. How to Add New Intents
1. Open `ml/dataset/intent_dataset.csv`.
2. Add multiple sample utterances for your new intent:
   ```csv
   zoom document,ZOOM_IN,Presentation
   enlarge page,ZOOM_IN,Presentation
   ```
3. Run the training script: `python ml/train_model.py`.
4. In `backend/speech_command.py`, add the intent mapping to `INTENT_ACTION_MAP`:
   ```python
   "ZOOM_IN": {"key": "pres_zoom_in", "category": "Presentation", "action": "pres_cmd", "command_type": "zoom_in"}
   ```
