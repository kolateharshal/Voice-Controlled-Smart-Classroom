# Technical Documentation - Voice-Controlled Smart Classroom Platform

---

## 1. System Architecture

```mermaid
graph TD
    Client[Web Browser Frontend HTML5 / JS / Bootstrap 5] -->|HTTP REST API| Flask[Flask Backend Controller app.py / auth.py]
    Client -->|Audio Stream| Vosk[Vosk Offline Speech Engine]
    Client -->|Audio Stream| SB[SpeechBrain + MFCC Biometrics]
    Flask -->|SQL Queries| DB[(SQLite Database smart_classroom.db)]
    Flask -->|REST Request| Judge0[Judge0 Code Execution API]
    Flask -->|REST Request| Gemini[Google Gemini v1.5 Flash API]
    Flask -->|PDF Rendering| PDF[PDF.js Viewer Engine]
    Flask -->|Canvas State| Fabric[Fabric.js Whiteboard Engine]
```

---

## 2. Directory Structure

```text
Voice-Controlled-Smart-Classroom/
├── app.py                      # Application Factory & View Routes
├── run.py                      # Production Entry Point Launcher
├── config.py                   # Configuration & Logging Handlers
├── requirements.txt            # Python Dependencies Specification
├── .env.example                # Environment Variable Template
├── README.md                   # Project Overview & Setup Instructions
├── USER_MANUAL.md              # User Manual Guide
├── TECHNICAL_DOCUMENTATION.md  # Architectural & Schema Specification
├── backend/
│   ├── auth.py                 # User Authentication & REST API Endpoints
│   ├── database.py             # SQLite Connection & CRUD Operations
│   ├── speech_auth.py          # SpeechBrain + MFCC Voice Biometrics
│   ├── speech_command.py       # Vosk Voice Command Recognition Engine
│   ├── presentation.py         # PDF/PPT Presentation Manager
│   ├── compiler.py             # Monaco Editor & Judge0 Execution Engine
│   ├── ai_debug.py             # Google Gemini AI Programming Assistant
│   ├── whiteboard.py           # Fabric.js Smart Whiteboard State Manager
│   ├── dashboard.py            # Unified Control Panel Integration Engine
│   ├── session.py              # Session Lifecycle, Reports & Backups Manager
│   ├── system.py               # System Diagnostics & Health Monitoring
│   └── utils.py                # Decorators, Security & Utility Helpers
├── database/
│   └── schema.sql              # 14-Table SQLite Relational Schema
├── static/
│   ├── css/                    # Custom CSS Stylesheets
│   ├── js/                     # Client-Side Application Modules
│   └── uploads/                # User Uploads, Presentations & Drawings
├── templates/                  # Jinja2 HTML Templates
├── reports/                    # Generated PDF Session Reports
├── backups/                    # Saved System Data Archives (JSON/ZIP)
└── logs/                       # Rotating Structured Application Logs
```

---

## 3. Database Schema Overview (14 SQLite Tables)

1. `users`: User credentials, password hash, profile picture, and voice embedding path.
2. `voice_profiles`: MFCC features and SpeechBrain embedding metrics.
3. `presentations`: Uploaded PDF/PPT metadata, converted PDF path, favorite status.
4. `notes`: Presentation slide notes.
5. `commands`: Vosk voice command logs, status, and execution time.
6. `code_history`: Program source code, language, stdin, output, memory, and status.
7. `ai_history`: Gemini AI request type, code context, and response text.
8. `whiteboard_history`: Drawing name, JSON state, thumbnail image path.
9. `activity_log`: Live activity feed events, module, details, timestamp.
10. `notifications`: Alert notifications, category, read status.
11. `sessions`: Session lifecycle status, login/logout time, duration, last module.
12. `session_data`: 60s auto-save state (PDF page, code, whiteboard file, AI chat, theme).
13. `reports`: PDF session report metadata and storage paths.
14. `backups`: Manual data backup archives metadata.

---

## 4. API Endpoints Directory

| Endpoint | Method | Description |
|---|---|---|
| `/health` | GET | Public System Health Diagnostic check |
| `/system/status` | GET | Real-time system resources & database check |
| `/system/logs` | GET | Log tail reader |
| `/system/version` | GET | Version metadata |
| `/system/about` | GET | System features summary |
| `/dashboard/analytics` | GET | Dashboard usage statistics |
| `/dashboard/activity` | GET | Activity timeline feed |
| `/dashboard/search` | GET | Global search query endpoint |
| `/compiler/execute` | POST | Execute code via Judge0 REST API |
| `/ai/debug` | POST | 1-click debug compiler error with Gemini AI |
| `/ai/explain` | POST | Line-by-line code explanation |
| `/whiteboard/save` | POST | Save Fabric.js whiteboard JSON state & PNG thumbnail |
| `/session/save` | POST | 60s auto-save session state |
| `/session/report` | POST | Generate PDF session report |
| `/session/backup` | POST | Create manual ZIP/JSON data backup |
| `/voice/process_command` | POST | Process audio command via Vosk engine |
| `/voice/verify_speaker` | POST | SpeechBrain + MFCC voice biometric verification |
