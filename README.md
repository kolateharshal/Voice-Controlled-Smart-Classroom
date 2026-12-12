# Voice-Controlled Smart Classroom Platform

> **An AI-powered, voice-interactive educational workspace integrating biometrics, offline speech commands, multi-language compilation, Gemini AI assistance, interactive smart whiteboard, and session analytics.**

---

## 🌟 Key Features

1. **User Authentication & Profile Management**
   - Secure registration, password hashing (PBKDF2/SHA-256), session security, and profile customization.

2. **Voice Biometric Authentication (SpeechBrain + MFCC)**
   - Speaker enrollment and verification using SpeechBrain deep embeddings and 40 MFCC acoustic features with cosine similarity matching.

3. **Offline Voice Command Engine (Vosk)**
   - Hands-free microphone control across all modules without requiring internet access.

4. **PDF/PPT Presentation Module**
   - Upload and view lecture slides with PDF.js rendering, page navigation, and 1-click whiteboard annotation.

5. **Multi-Language Monaco Compiler (Python, C++, Java)**
   - Visual Studio Code Monaco Editor frontend backed by Judge0 REST API code execution.

6. **Google Gemini AI Programming Assistant**
   - 1-click debugging, line-by-line explanation, performance optimization, and complexity analysis (Time & Space $O(N)$).

7. **Interactive Smart Whiteboard (Fabric.js)**
   - Freehand drawing tools (Pen, Marker, Highlighter, Eraser), geometric shapes, text notes, auto-save, multi-format export (PNG, JPEG, SVG, PDF, JSON), and Gemini AI note summarization.

8. **System Integration & Unified Dashboard**
   - Central control panel with global search, notifications drawer, live activity timeline, and real-time statistics.

9. **Session Management, Auto-Save, Reports & Analytics**
   - Automated 60-second state auto-save, crash auto-recovery, PDF session report generation, manual ZIP/JSON backups, and Chart.js usage analytics.

10. **System Diagnostics & Health Monitoring**
    - Production health endpoints (`/health`, `/system/status`), storage checks, and rotating file loggers.

---

## 🚀 Quick Start & Installation Guide

### Prerequisites
- **Python 3.10+**
- **SQLite 3**
- **LibreOffice** (Optional, for automatic `.ppt`/`.pptx` to `.pdf` conversion)

### 1. Clone & Setup Virtual Environment
```bash
cd "Voice-Controlled-Smart-Classroom"
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and insert your API keys:
```bash
cp .env.example .env
```
Edit `.env`:
```ini
SECRET_KEY=your_secret_key
GEMINI_API_KEY=your_google_gemini_api_key
JUDGE0_API_KEY=your_judge0_api_key
```

### 4. Download Vosk Offline Model (Optional for Voice Control)
Download `vosk-model-small-en-us` and extract to `models/vosk-model-small-en-us`.

### 5. Launch Application
```bash
python run.py
```
Open your browser and navigate to: `http://127.0.0.1:5000`

---

## 📚 Project Documentation

- **User Guide**: See [USER_MANUAL.md](file:///d:/final%20year%20project/Voice-Controlled-Smart-Classroom/USER_MANUAL.md) for full walkthroughs.
- **Technical Architecture**: See [TECHNICAL_DOCUMENTATION.md](file:///d:/final%20year%20project/Voice-Controlled-Smart-Classroom/TECHNICAL_DOCUMENTATION.md) for database schemas and API endpoints directory.
