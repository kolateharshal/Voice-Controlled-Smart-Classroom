# User Manual - Voice-Controlled Smart Classroom

---

## Table of Contents
1. [Introduction](#1-introduction)
2. [User Account & Profile Management](#2-user-account--profile-management)
3. [Voice Authentication (SpeechBrain + MFCC)](#3-voice-authentication-speechbrain--mfcc)
4. [Offline Voice Commands (Vosk Engine)](#4-offline-voice-commands-vosk-engine)
5. [Smart Dashboard](#5-smart-dashboard)
6. [Presentation Module (PDF/PPT)](#6-presentation-module-pdfppt)
7. [Monaco Editor & Judge0 Compiler](#7-monaco-editor--judge0-compiler)
8. [Gemini AI Programming Assistant](#8-gemini-ai-programming-assistant)
9. [Interactive Smart Whiteboard (Fabric.js)](#9-interactive-smart-whiteboard-fabricjs)
10. [Session Management, Reports & Backups](#10-session-management-reports--backups)

---

## 1. Introduction
The **Voice-Controlled Smart Classroom** is an interactive educational platform designed for educators and students. It allows hands-free voice control over lecture presentations, multi-language code compilation, AI debugging assistance, and interactive whiteboard note-taking.

---

## 2. User Account & Profile Management
- **Registration**: Navigate to `/register`, enter your Full Name, Username, Email, and Password.
- **Login**: Navigate to `/login` to access your workspace.
- **Profile Customization**: Access `/profile` to update your details, change password, or upload a custom profile picture.

---

## 3. Voice Authentication (SpeechBrain + MFCC)
1. Go to **Profile & Voice Settings** (`/profile`).
2. Click **Record Voice Sample** and speak the prompt phrase 5 times.
3. The system extracts 40 MFCC coefficients and SpeechBrain acoustic embeddings.
4. On future logins, click **Verify Voice** to authenticate using your unique voice signature.

---

## 4. Offline Voice Commands (Vosk Engine)
Click the floating **Microphone Button** or utter supported phrases:
- `"open dashboard"` / `"open compiler"` / `"open whiteboard"` / `"open session"`
- `"next slide"` / `"previous slide"` / `"zoom in"` / `"zoom out"`
- `"run code"` / `"debug code"` / `"explain code"` / `"optimize code"`
- `"pen mode"` / `"marker mode"` / `"draw rectangle"` / `"draw circle"` / `"save drawing"`
- `"save session"` / `"restore session"` / `"create backup"` / `"generate report"`

---

## 5. Smart Dashboard
The central control panel features:
- **Global Search**: Type in the topbar search bar to instantly locate presentations, code snippets, AI history, and drawings.
- **Notifications Drawer**: Bell icon displaying automated alerts.
- **Live Activity Timeline**: Log of recent actions.

---

## 6. Presentation Module (PDF/PPT)
- Upload `.pdf`, `.ppt`, or `.pptx` lecture files.
- Navigate pages via UI buttons or voice (`"next slide"`, `"previous slide"`).
- Click **Annotate on Whiteboard** to open slides directly on the whiteboard canvas.

---

## 7. Monaco Editor & Judge0 Compiler
- Write Python, C++, or Java code in Visual Studio Code Monaco Editor.
- Select target language and provide optional `stdin` input.
- Click **Run Code** or say `"run code"` to execute via Judge0 REST API.

---

## 8. Gemini AI Programming Assistant
- Click **Ask AI Debug** or say `"debug code"` when compilation fails.
- Use quick action buttons: **Explain Code**, **Optimize**, **Complexity Analysis**, or interactive chat.

---

## 9. Interactive Smart Whiteboard (Fabric.js)
- Select drawing tools: Pen, Marker, Highlighter, Eraser.
- Add shapes (Rectangle, Circle, Line) and text notes.
- Click **Summarize Notes with Gemini AI** to generate AI summaries of text notes.
- Export in PNG, JPEG, SVG, PDF, or JSON format.

---

## 10. Session Management, Reports & Backups
- Access `/session` to view active session status and live Chart.js analytics.
- **Auto-Save**: Saves work every 60 seconds.
- **Crash Recovery**: Automatically prompts to restore unclosed sessions upon login.
- **PDF Reports**: Click **Generate PDF Report** to download session summary reports.
- **Data Backup**: Click **Create Manual Backup** to save JSON/ZIP archives of your data.
