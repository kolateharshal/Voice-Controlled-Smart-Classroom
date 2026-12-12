"""
Offline Training Pipeline for ML Intent Classifier.
Trains TF-IDF Vectorizer + Logistic Regression model from intent_dataset.csv,
evaluates performance metrics, and serializes model artifacts.
"""

import os
import sys
import json
import time
from datetime import datetime
import pandas as pd
import numpy as np
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix
)

# Ensure ML package imports work
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from ml.config import (
    DATASET_PATH, MODEL_DIR, CLASSIFIER_PATH, VECTORIZER_PATH, METADATA_PATH,
    RANDOM_STATE, TEST_SIZE, TFIDF_PARAMS, LOGREG_PARAMS
)
from ml.preprocess import preprocess_text


def load_and_validate_dataset(csv_path: str) -> pd.DataFrame:
    """Load dataset, validate schema, remove duplicates and blank rows."""
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Dataset not found at: {csv_path}")

    df = pd.read_csv(csv_path)
    required_cols = {'text', 'intent'}
    if not required_cols.issubset(df.columns):
        raise ValueError(f"Dataset must contain columns: {required_cols}. Found: {df.columns.tolist()}")

    initial_count = len(df)

    # Clean whitespace and drop NaNs
    df['text'] = df['text'].astype(str).apply(preprocess_text)
    df['intent'] = df['intent'].astype(str).str.strip().str.upper()

    # Drop blank rows
    df = df[df['text'] != '']
    df = df[df['intent'] != '']

    # Drop duplicates
    df = df.drop_duplicates(subset=['text', 'intent'])

    # Shuffle dataset
    df = df.sample(frac=1.0, random_state=RANDOM_STATE).reset_index(drop=True)

    print(f"[Dataset] Loaded {len(df)} valid samples ({initial_count - len(df)} duplicates/invalid removed).")
    print(f"[Dataset] Number of unique intents: {df['intent'].nunique()}")

    return df


def train_and_evaluate():
    """Execute complete offline training and evaluation pipeline."""
    start_time = time.time()
    print("=" * 65)
    print("  OFFLINE ML INTENT CLASSIFIER TRAINING PIPELINE")
    print("=" * 65)

    # 1. Load Dataset
    df = load_and_validate_dataset(DATASET_PATH)
    X_raw = df['text'].values
    y_raw = df['intent'].values

    # Check minimum class size for stratification
    class_counts = df['intent'].value_counts()
    min_count = class_counts.min()
    can_stratify = (min_count >= 2) and (int(len(X_raw) * TEST_SIZE) >= len(class_counts))

    stratify_target = y_raw if can_stratify else None

    # 2. Train / Test Split (80% / 20%)
    X_train, X_test, y_train, y_test = train_test_split(
        X_raw, y_raw,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=stratify_target
    )
    print(f"[Split] Training samples: {len(X_train)} (80%), Test samples: {len(X_test)} (20%) (Stratified: {can_stratify})")

    # 3. TF-IDF Feature Extraction
    print(f"[TF-IDF] Fitting vectorizer with params: {TFIDF_PARAMS}")
    vectorizer = TfidfVectorizer(**TFIDF_PARAMS)
    X_train_tfidf = vectorizer.fit_transform(X_train)
    X_test_tfidf = vectorizer.transform(X_test)
    vocab_size = len(vectorizer.vocabulary_)
    print(f"[TF-IDF] Vocabulary size: {vocab_size} n-grams")

    # 4. Logistic Regression Classifier Training
    print(f"[Model] Training Logistic Regression classifier with params: {LOGREG_PARAMS}")
    classifier = LogisticRegression(**LOGREG_PARAMS)
    classifier.fit(X_train_tfidf, y_train)

    # 5. Evaluation on Training & Test Sets
    y_train_pred = classifier.predict(X_train_tfidf)
    y_test_pred = classifier.predict(X_test_tfidf)

    train_acc = accuracy_score(y_train, y_train_pred)
    test_acc = accuracy_score(y_test, y_test_pred)
    prec_weighted = precision_score(y_test, y_test_pred, average='weighted', zero_division=0)
    rec_weighted = recall_score(y_test, y_test_pred, average='weighted', zero_division=0)
    f1_weighted = f1_score(y_test, y_test_pred, average='weighted', zero_division=0)

    print("\n" + "-" * 65)
    print("  MODEL EVALUATION RESULTS")
    print("-" * 65)
    print(f"  Training Accuracy   : {train_acc * 100:.2f}%")
    print(f"  Validation Accuracy : {test_acc * 100:.2f}%")
    print(f"  Weighted Precision  : {prec_weighted * 100:.2f}%")
    print(f"  Weighted Recall     : {rec_weighted * 100:.2f}%")
    print(f"  Weighted F1-Score   : {f1_weighted * 100:.2f}%")
    print("-" * 65)

    # Classification Report
    print("\n[Classification Report]")
    print(classification_report(y_test, y_test_pred, zero_division=0))

    # Top Confused Classes (if any errors exist)
    conf_matrix = confusion_matrix(y_test, y_test_pred, labels=classifier.classes_)
    confused_pairs = []
    for i, actual in enumerate(classifier.classes_):
        for j, pred in enumerate(classifier.classes_):
            if i != j and conf_matrix[i][j] > 0:
                confused_pairs.append((actual, pred, conf_matrix[i][j]))
    
    confused_pairs.sort(key=lambda x: x[2], reverse=True)
    if confused_pairs:
        print("\n[Top Confused Intents]:")
        for actual, pred, count in confused_pairs[:3]:
            print(f"  - Actual: '{actual}' -> Predicted: '{pred}' ({count} times)")
    else:
        print("\n[Top Confused Intents]: None (100% precision on test set)")

    # 6. Fit Final Model on Complete Dataset for Maximum Production Coverage
    print(f"\n[Production Model] Fitting vectorizer & classifier on full dataset ({len(df)} samples)...")
    final_vectorizer = TfidfVectorizer(**TFIDF_PARAMS)
    X_full_tfidf = final_vectorizer.fit_transform(X_raw)
    final_classifier = LogisticRegression(**LOGREG_PARAMS)
    final_classifier.fit(X_full_tfidf, y_raw)

    # 7. Serialization
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(final_classifier, CLASSIFIER_PATH)
    joblib.dump(final_vectorizer, VECTORIZER_PATH)
    print(f"\n[Saved] Final Classifier saved to: {CLASSIFIER_PATH}")
    print(f"[Saved] Final Vectorizer saved to: {VECTORIZER_PATH}")

    # 8. Metadata Generation
    metadata = {
        "model_name": "TFIDF_LogisticRegression_IntentClassifier",
        "version": "1.0.0",
        "training_timestamp": datetime.now().isoformat() + "Z",
        "training_duration_seconds": round(time.time() - start_time, 3),
        "dataset_samples": len(df),
        "num_intents": int(df['intent'].nunique()),
        "intents_list": sorted(df['intent'].unique().tolist()),
        "vocabulary_size": len(final_vectorizer.vocabulary_),
        "metrics": {
            "training_accuracy": round(float(train_acc), 4),
            "validation_accuracy": round(float(test_acc), 4),
            "precision_weighted": round(float(prec_weighted), 4),
            "recall_weighted": round(float(rec_weighted), 4),
            "f1_score_weighted": round(float(f1_weighted), 4)
        },
        "hyperparameters": {
            "tfidf": TFIDF_PARAMS,
            "logistic_regression": LOGREG_PARAMS
        }
    }

    with open(METADATA_PATH, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2)
    print(f"[Saved] Metadata saved to: {METADATA_PATH}")

    print("\n" + "=" * 65)
    print(f"  TRAINING COMPLETE ({time.time() - start_time:.2f}s) — MODEL READY FOR INFERENCE")
    print("=" * 65)

    return metadata


if __name__ == '__main__':
    train_and_evaluate()
