"""
Thread-safe, In-Memory Inference Module for ML Intent Classification.
Loads TF-IDF Vectorizer and Logistic Regression classifier once as persistent singletons.
Provides sub-5ms prediction latency with confidence thresholding and fallback logic.
"""

import os
import sys
import time
import threading
import joblib
import numpy as np

# Ensure imports work from workspace root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from ml.config import CLASSIFIER_PATH, VECTORIZER_PATH, CONFIDENCE_THRESHOLD
from ml.preprocess import preprocess_text

# Singleton Model Cache & Lock
_model_lock = threading.Lock()
_cached_classifier = None
_cached_vectorizer = None
_model_loaded = False


def load_intent_model():
    """
    Load serialized vectorizer and classifier into memory once (Thread-Safe Singleton).
    Subsequent calls immediately return cached instances.
    """
    global _cached_classifier, _cached_vectorizer, _model_loaded
    if _model_loaded and _cached_classifier is not None and _cached_vectorizer is not None:
        return _cached_classifier, _cached_vectorizer

    with _model_lock:
        if _model_loaded and _cached_classifier is not None and _cached_vectorizer is not None:
            return _cached_classifier, _cached_vectorizer

        if os.path.exists(CLASSIFIER_PATH) and os.path.exists(VECTORIZER_PATH):
            try:
                t0 = time.perf_counter()
                _cached_classifier = joblib.load(CLASSIFIER_PATH)
                _cached_vectorizer = joblib.load(VECTORIZER_PATH)
                _model_loaded = True
                load_ms = (time.perf_counter() - t0) * 1000.0
                print(f"[ML Intent] Classifier & Vectorizer loaded once in {load_ms:.2f}ms.")
                return _cached_classifier, _cached_vectorizer
            except Exception as e:
                print(f"[ML Intent Warning] Could not load ML model: {e}")
                return None, None
        else:
            return None, None


def predict_intent(text: str, threshold: float = CONFIDENCE_THRESHOLD):
    """
    Predict user intent from speech recognition transcription.
    
    Args:
        text: Raw recognized speech string.
        threshold: Minimum confidence probability (default 0.55).
        
    Returns:
        tuple: (intent_str, confidence_float)
               Returns ("UNKNOWN", confidence) if confidence < threshold or on error.
    """
    if not text or not isinstance(text, str):
        return "UNKNOWN", 0.0

    cleaned_text = preprocess_text(text)
    if not cleaned_text:
        return "UNKNOWN", 0.0

    classifier, vectorizer = load_intent_model()
    if classifier is None or vectorizer is None:
        return "UNKNOWN", 0.0

    try:
        t0 = time.perf_counter()
        
        # 1. Transform text via TF-IDF vectorizer
        features = vectorizer.transform([cleaned_text])

        # 2. Predict class probabilities
        probabilities = classifier.predict_proba(features)[0]
        max_idx = np.argmax(probabilities)
        confidence = float(probabilities[max_idx])
        predicted_intent = str(classifier.classes_[max_idx])

        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        # 3. Confidence Threshold Guard
        if confidence < threshold:
            return "UNKNOWN", round(confidence, 4)

        return predicted_intent, round(confidence, 4)

    except Exception as e:
        print(f"[ML Intent Error] Prediction failed for '{text}': {e}")
        return "UNKNOWN", 0.0
