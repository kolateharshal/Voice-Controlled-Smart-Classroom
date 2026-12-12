"""
Production Entry Point Launcher for Voice-Controlled Smart Classroom.
Initializes SQLite database schema, creates application directories, and launches Flask server.
"""

import os
from config import Config
from backend.database import create_tables
from app import create_app

def main():
    print("=" * 70)
    print("  VOICE-CONTROLLED SMART CLASSROOM PLATFORM")
    print("  Initializing Database & Application System...")
    print("=" * 70)

    # 1. Initialize SQLite tables and schema migrations
    create_tables()

    # 2. Pre-warm ML Components (Vosk ASR, ML Intent Classifier, SpeechBrain)
    print("\n[INFO] Pre-warming ML & Speech Components...")
    try:
        from ml.predict import load_intent_model
        load_intent_model()
        print("  -> [ML Intent Classifier] Loaded into memory.")
    except Exception as e:
        print(f"  -> [ML Intent Classifier Warning] {e}")

    try:
        from backend.speech_command import init_vosk_model
        init_vosk_model()
        print("  -> [Vosk ASR Engine] Loaded into memory.")
    except Exception as e:
        print(f"  -> [Vosk ASR Warning] {e}")

    try:
        from backend.speech_auth import _init_speechbrain
        _init_speechbrain()
        print("  -> [SpeechBrain Biometrics] Loaded into memory.")
    except Exception as e:
        print(f"  -> [SpeechBrain Warning] {e}")

    # 3. Instantiate Flask App
    app = create_app()

    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "127.0.0.1")

    print(f"\n[SUCCESS] Server running on http://{host}:{port}")
    print(f"[SUCCESS] Access the application at: http://localhost:{port}")
    print("[INFO] Press CTRL+C to terminate application.\n")

    app.run(host=host, port=port, debug=False)

if __name__ == "__main__":
    main()
