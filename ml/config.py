"""
Configuration settings for Offline ML Intent Classifier Module.
Defines model parameters, file paths, and confidence thresholds.
"""

import os

# Base Directories
ML_BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(ML_BASE_DIR, '..'))

# Dataset & Model Paths
DATASET_PATH = os.path.join(ML_BASE_DIR, 'dataset', 'intent_dataset.csv')
MODEL_DIR = os.path.join(ML_BASE_DIR, 'model')
CLASSIFIER_PATH = os.path.join(MODEL_DIR, 'intent_classifier.pkl')
VECTORIZER_PATH = os.path.join(MODEL_DIR, 'tfidf_vectorizer.pkl')
METADATA_PATH = os.path.join(MODEL_DIR, 'model_metadata.json')

# Hyperparameters & Inference Threshold
CONFIDENCE_THRESHOLD = 0.55
RANDOM_STATE = 42
TEST_SIZE = 0.20

# TF-IDF Parameters
TFIDF_PARAMS = {
    'lowercase': True,
    'ngram_range': (1, 3),
    'min_df': 1,
    'max_df': 0.95,
    'sublinear_tf': True,
    'strip_accents': 'unicode'
}

# Logistic Regression Parameters
LOGREG_PARAMS = {
    'solver': 'lbfgs',
    'max_iter': 2500,
    'C': 15.0,
    'random_state': RANDOM_STATE
}
