import os
import re
import time
import json
import logging
import threading
import queue
from config import Config
from backend.database import save_command_log, get_command_history, clear_command_history, log_command_history

cmd_logger = logging.getLogger('commands_logger')

# ─── Task 10: Voice Performance Logger (logs/voice_performance.log) ─
_perf_log_path = os.path.join(Config.BASE_DIR, 'logs', 'voice_performance.log')
os.makedirs(os.path.dirname(_perf_log_path), exist_ok=True)
_perf_logger = logging.getLogger('voice_perf_logger')
if not _perf_logger.handlers:
    _handler = logging.FileHandler(_perf_log_path, encoding='utf-8')
    _handler.setFormatter(logging.Formatter('%(asctime)s | %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
    _perf_logger.addHandler(_handler)
    _perf_logger.setLevel(logging.INFO)

# Fast-Path Command Routing Cache
_COMMAND_CACHE = {}
_CACHE_MAX_SIZE = 1000
_cache_lock = threading.Lock()

def log_voice_performance(recognized_text, ml_intent, confidence, fallback_used, latency_ms, module_name, success=True):
    """Structured Performance Logger recording sub-millisecond metrics."""
    try:
        log_line = (
            f"text=\"{recognized_text}\" | "
            f"intent=\"{ml_intent}\" | "
            f"confidence={confidence:.4f} | "
            f"fallback={fallback_used} | "
            f"latency={latency_ms:.2f}ms | "
            f"module=\"{module_name}\" | "
            f"success={success}"
        )
        _perf_logger.info(log_line)
    except Exception:
        pass

# ─── Singleton Recognizer & Threading State ───────────────────
_vosk_model = None
_persistent_recognizer = None
_recognizer_lock = threading.Lock()
_listener_active = False

# Non-blocking Command Execution Queue & Worker Thread
_command_queue = queue.Queue(maxsize=1000)
_worker_thread = None
_worker_running = False

# Deduplication Cache: (user_id, phrase) -> timestamp
_dedup_lock = threading.Lock()
_last_execution_cache = {}
DEDUP_WINDOW_SEC = 0.35  # Ignore duplicate execution within 350ms

# Request ID Idempotency Cache: request_id -> (timestamp, response_dict)
_REQUEST_ID_LOCK = threading.Lock()
_PROCESSED_REQUEST_IDS = {}

def get_commands_logger():
    return logging.getLogger('commands_logger')

def init_vosk_model():
    """
    Load Vosk Speech Recognition Model and KaldiRecognizer once during startup.
    Keeps ONE persistent model and ONE persistent recognizer alive throughout runtime.
    """
    global _vosk_model, _persistent_recognizer
    with _recognizer_lock:
        if _vosk_model is not None and _persistent_recognizer is not None:
            return _vosk_model

        candidate_paths = [
            Config.VOSK_MODEL_PATH,
            os.path.join(Config.BASE_DIR, Config.VOSK_MODEL_PATH) if not os.path.isabs(Config.VOSK_MODEL_PATH) else Config.VOSK_MODEL_PATH,
            os.path.join(Config.BASE_DIR, 'models', 'vosk-model-small-en-us-0.15'),
            os.path.join(Config.BASE_DIR, 'models', 'vosk-model-small-en-us'),
        ]

        model_path = None
        for p in candidate_paths:
            if p and os.path.exists(p):
                model_path = p
                break

        if model_path:
            try:
                from vosk import Model, KaldiRecognizer
                if _vosk_model is None or _vosk_model == "VOSK_TEXT_BRIDGE":
                    t_start = time.perf_counter()
                    _vosk_model = Model(model_path)
                    load_dur = (time.perf_counter() - t_start) * 1000.0
                    cmd_logger.info(f"Vosk Model loaded once in {load_dur:.1f}ms from: {model_path}")
                
                if _persistent_recognizer is None:
                    _persistent_recognizer = KaldiRecognizer(_vosk_model, Config.SAMPLE_RATE)
                    _persistent_recognizer.SetWords(True)
                    cmd_logger.info("Persistent KaldiRecognizer initialized and active.")
                
                # Preload ML Intent Classifier Singleton
                try:
                    from ml.predict import load_intent_model
                    load_intent_model()
                except Exception as ml_err:
                    cmd_logger.debug(f"ML intent model preload notice: {ml_err}")

                return _vosk_model
            except Exception as e:
                cmd_logger.warning(f"Vosk Model initialization notice: {e}")
                _vosk_model = "VOSK_TEXT_BRIDGE"
                return _vosk_model
        else:
            cmd_logger.info(f"Vosk model path '{Config.VOSK_MODEL_PATH}' ready for model files download. Command Parser active.")
            _vosk_model = "VOSK_TEXT_BRIDGE"
            return _vosk_model

def get_persistent_recognizer():
    """Retrieve the single persistent KaldiRecognizer instance with auto-recovery."""
    global _persistent_recognizer
    if _persistent_recognizer is None:
        init_vosk_model()
    return _persistent_recognizer

def reset_recognizer():
    """Safely reset persistent recognizer audio buffer without reloading model."""
    global _persistent_recognizer
    with _recognizer_lock:
        if _persistent_recognizer and hasattr(_persistent_recognizer, 'Reset'):
            try:
                _persistent_recognizer.Reset()
                cmd_logger.info("Persistent KaldiRecognizer state reset successfully.")
            except Exception as e:
                cmd_logger.error(f"Error resetting KaldiRecognizer: {e}")

def _command_worker_loop():
    """Background worker daemon thread that consumes from the non-blocking command queue."""
    global _worker_running
    cmd_logger.info("Non-blocking Command Worker Thread started.")
    while _worker_running:
        try:
            task = _command_queue.get(timeout=0.5)
            if task is None:
                break
            
            user_id = task.get('user_id')
            raw_text = task.get('text', '')
            callback = task.get('callback')
            recognition_time_ms = task.get('recognition_time_ms', 0.0)

            result = process_voice_command(user_id, raw_text, recognition_time_ms=recognition_time_ms)
            if callback and callable(callback):
                try:
                    callback(result)
                except Exception as cb_err:
                    cmd_logger.error(f"Worker callback error: {cb_err}")

            _command_queue.task_done()
        except queue.Empty:
            continue
        except Exception as e:
            cmd_logger.error(f"Worker thread error processing command: {e}")

def start_command_worker():
    """Start background worker thread if not already running."""
    global _worker_thread, _worker_running
    if _worker_running and _worker_thread and _worker_thread.is_alive():
        return
    _worker_running = True
    _worker_thread = threading.Thread(target=_command_worker_loop, daemon=True, name="VoiceCommandWorker")
    _worker_thread.start()

def enqueue_command(user_id, command_text, recognition_time_ms=0.0, callback=None):
    """Enqueue command for non-blocking background execution."""
    start_command_worker()
    _command_queue.put({
        'user_id': user_id,
        'text': command_text,
        'recognition_time_ms': recognition_time_ms,
        'callback': callback
    })
    return {"queued": True, "status": "Processing in background"}

def start_listener():
    """Activate Voice Listener state and initialize recognizer & worker."""
    global _listener_active
    _listener_active = True
    init_vosk_model()
    start_command_worker()
    cmd_logger.info("Voice Command Listener STARTED (Persistent recognizer + Worker active).")
    return {"status": "Listening", "active": True}

def stop_listener():
    """Deactivate Voice Listener state."""
    global _listener_active
    _listener_active = False
    cmd_logger.info("Voice Command Listener STOPPED.")
    return {"status": "Stopped", "active": False}

def get_listener_status():
    """Get current listener state."""
    return {"status": "Listening" if _listener_active else "Stopped", "active": _listener_active}

# ─── Predefined Command Rules & Mappings ─────────────────────
PREDEFINED_COMMANDS = {
    # 1. Dashboard & Global Navigation Commands
    "open dashboard": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},
    "go home": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},
    "go to dashboard": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},
    "open profile": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "go to profile": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "update profile": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "open settings": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "go to settings": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "back to dashboard": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},
    "logout": {"key": "logout", "category": "Dashboard", "action": "navigate", "target": "/logout"},
    "sign out": {"key": "logout", "category": "Dashboard", "action": "navigate", "target": "/logout"},
    "log out": {"key": "logout", "category": "Dashboard", "action": "navigate", "target": "/logout"},
    "back": {"key": "back", "category": "System", "action": "sys_cmd", "command_type": "back"},
    "go back": {"key": "back", "category": "System", "action": "sys_cmd", "command_type": "back"},
    "refresh": {"key": "refresh", "category": "System", "action": "sys_cmd", "command_type": "refresh"},
    "refresh page": {"key": "refresh", "category": "System", "action": "sys_cmd", "command_type": "refresh"},
    # 1. Page & Viewport Scrolling Commands (Deleted and Re-added)
    "scroll down": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "scroll the page down": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "scroll down page": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "move down": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "go down": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "page down": {"key": "page_down", "category": "System", "action": "sys_cmd", "command_type": "page_down"},
    "down": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "scroll up": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "scroll the page up": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "scroll up page": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "move up": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "go up": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "page up": {"key": "page_up", "category": "System", "action": "sys_cmd", "command_type": "page_up"},
    "up": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "scroll top": {"key": "scroll_top", "category": "System", "action": "sys_cmd", "command_type": "scroll_top"},
    "scroll to top": {"key": "scroll_top", "category": "System", "action": "sys_cmd", "command_type": "scroll_top"},
    "go to top": {"key": "scroll_top", "category": "System", "action": "sys_cmd", "command_type": "scroll_top"},
    "top": {"key": "scroll_top", "category": "System", "action": "sys_cmd", "command_type": "scroll_top"},
    "scroll bottom": {"key": "scroll_bottom", "category": "System", "action": "sys_cmd", "command_type": "scroll_bottom"},
    "scroll to bottom": {"key": "scroll_bottom", "category": "System", "action": "sys_cmd", "command_type": "scroll_bottom"},
    "go to bottom": {"key": "scroll_bottom", "category": "System", "action": "sys_cmd", "command_type": "scroll_bottom"},
    "bottom": {"key": "scroll_bottom", "category": "System", "action": "sys_cmd", "command_type": "scroll_bottom"},
    "stop listening": {"key": "stop_listening", "category": "System", "action": "sys_cmd", "command_type": "stop_listening"},
    "start listening": {"key": "start_listening", "category": "System", "action": "sys_cmd", "command_type": "start_listening"},

    # 2. Presentation Commands (PDF.js Voice Controls)
    "open presentation": {"key": "open_presentation", "category": "Presentation", "action": "slide_nav", "command_type": "open"},
    "go to presentation": {"key": "open_presentation", "category": "Presentation", "action": "navigate", "target": "/dashboard#presentations"},
    "upload pdf": {"key": "upload_pdf", "category": "Presentation", "action": "slide_nav", "command_type": "upload_pdf"},
    "upload ppt": {"key": "upload_ppt", "category": "Presentation", "action": "slide_nav", "command_type": "upload_ppt"},
    "next slide": {"key": "next_slide", "category": "Presentation", "action": "slide_nav", "command_type": "next"},
    "next page": {"key": "next_slide", "category": "Presentation", "action": "slide_nav", "command_type": "next"},
    "previous slide": {"key": "prev_slide", "category": "Presentation", "action": "slide_nav", "command_type": "prev"},
    "previous page": {"key": "prev_slide", "category": "Presentation", "action": "slide_nav", "command_type": "prev"},
    "prev slide": {"key": "prev_slide", "category": "Presentation", "action": "slide_nav", "command_type": "prev"},
    "first page": {"key": "first_page", "category": "Presentation", "action": "slide_nav", "command_type": "first_page"},
    "first slide": {"key": "first_page", "category": "Presentation", "action": "slide_nav", "command_type": "first_page"},
    "last page": {"key": "last_page", "category": "Presentation", "action": "slide_nav", "command_type": "last_page"},
    "last slide": {"key": "last_page", "category": "Presentation", "action": "slide_nav", "command_type": "last_page"},
    "zoom in": {"key": "zoom_in", "category": "Presentation", "action": "slide_nav", "command_type": "zoom_in"},
    "zoom out": {"key": "zoom_out", "category": "Presentation", "action": "slide_nav", "command_type": "zoom_out"},
    "fit screen": {"key": "fit_screen", "category": "Presentation", "action": "slide_nav", "command_type": "fit_screen"},
    "fit width": {"key": "fit_width", "category": "Presentation", "action": "slide_nav", "command_type": "fit_width"},
    "actual size": {"key": "actual_size", "category": "Presentation", "action": "slide_nav", "command_type": "actual_size"},
    "fullscreen": {"key": "fullscreen", "category": "Presentation", "action": "slide_nav", "command_type": "fullscreen"},
    "full screen": {"key": "fullscreen", "category": "Presentation", "action": "slide_nav", "command_type": "fullscreen"},
    "enter fullscreen": {"key": "enter_fullscreen", "category": "Presentation", "action": "slide_nav", "command_type": "enter_fullscreen"},
    "exit fullscreen": {"key": "exit_fullscreen", "category": "Presentation", "action": "slide_nav", "command_type": "exit_fullscreen"},
    "close presentation": {"key": "close_presentation", "category": "Presentation", "action": "slide_nav", "command_type": "close"},
    "download presentation": {"key": "download_presentation", "category": "Presentation", "action": "slide_nav", "command_type": "download"},
    "delete presentation": {"key": "delete_presentation", "category": "Presentation", "action": "slide_nav", "command_type": "delete"},
    "replace presentation": {"key": "replace_presentation", "category": "Presentation", "action": "slide_nav", "command_type": "replace"},
    "open viewer": {"key": "open_viewer", "category": "Presentation", "action": "slide_nav", "command_type": "open"},
    "close viewer": {"key": "close_viewer", "category": "Presentation", "action": "slide_nav", "command_type": "close"},
    "hide viewer": {"key": "hide_viewer", "category": "Presentation", "action": "slide_nav", "command_type": "minimize"},
    "show viewer": {"key": "show_viewer", "category": "Presentation", "action": "slide_nav", "command_type": "restore"},
    "open recent presentation": {"key": "open_recent", "category": "Presentation", "action": "slide_nav", "command_type": "open_recent"},
    "open first presentation": {"key": "open_first", "category": "Presentation", "action": "slide_nav", "command_type": "open_first"},
    "open last presentation": {"key": "open_last", "category": "Presentation", "action": "slide_nav", "command_type": "open_last"},

    # 3. Compiler Commands
    "open compiler": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "go to compiler": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "compiler": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "close compiler": {"key": "close_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard"},
    "exit compiler": {"key": "close_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard"},
    "open editor": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "select python": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "python mode": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "python mod": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "python moad": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "python model": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "switch to python": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "switch python": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "select python": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "select java": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "java mode": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "java mod": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "java moad": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "java model": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "switch to java": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "switch java": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "select c plus plus": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "c plus plus mode": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "c plus plus mod": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "c plus plus moad": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "c++ mode": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "cpp mode": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "cpp mod": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "select cpp": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "select c++": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "switch to cpp": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "switch to c++": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "switch cpp": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},

    # C, C#, JS, TS, HTML, CSS, JSON, SQL, Go, Rust
    "switch to c": {"key": "lang_c", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "c"},
    "c mode": {"key": "lang_c", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "c"},
    "c mod": {"key": "lang_c", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "c"},
    "select c": {"key": "lang_c", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "c"},
    "change language to c": {"key": "lang_c", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "c"},

    "switch to c sharp": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},
    "switch to csharp": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},
    "c sharp mode": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},
    "csharp mode": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},
    "select c sharp": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},
    "select csharp": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},
    "change language to c sharp": {"key": "lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "csharp"},

    "switch to javascript": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},
    "switch to js": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},
    "javascript mode": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},
    "js mode": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},
    "select javascript": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},
    "select js": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},
    "change language to javascript": {"key": "lang_javascript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "javascript"},

    "switch to typescript": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},
    "switch to ts": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},
    "typescript mode": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},
    "ts mode": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},
    "select typescript": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},
    "select ts": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},
    "change language to typescript": {"key": "lang_typescript", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "typescript"},

    "switch to html": {"key": "lang_html", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "html"},
    "html mode": {"key": "lang_html", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "html"},
    "select html": {"key": "lang_html", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "html"},
    "change language to html": {"key": "lang_html", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "html"},

    "switch to css": {"key": "lang_css", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "css"},
    "css mode": {"key": "lang_css", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "css"},
    "select css": {"key": "lang_css", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "css"},
    "change language to css": {"key": "lang_css", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "css"},

    "switch to json": {"key": "lang_json", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "json"},
    "json mode": {"key": "lang_json", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "json"},
    "select json": {"key": "lang_json", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "json"},
    "change language to json": {"key": "lang_json", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "json"},

    "switch to sql": {"key": "lang_sql", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "sql"},
    "sql mode": {"key": "lang_sql", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "sql"},
    "select sql": {"key": "lang_sql", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "sql"},
    "change language to sql": {"key": "lang_sql", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "sql"},

    "switch to go": {"key": "lang_go", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "go"},
    "go mode": {"key": "lang_go", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "go"},
    "golang mode": {"key": "lang_go", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "go"},
    "select go": {"key": "lang_go", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "go"},
    "change language to go": {"key": "lang_go", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "go"},

    "switch to rust": {"key": "lang_rust", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "rust"},
    "rust mode": {"key": "lang_rust", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "rust"},
    "select rust": {"key": "lang_rust", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "rust"},
    "change language to rust": {"key": "lang_rust", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "rust"},

    # Cursor & Dictation Newlines
    "new line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "next line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "go to next line": {"key": "next_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "next_line"},
    "enter": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "press enter": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "line break": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "insert line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "insert new line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "add line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "add new line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "start next line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "move up": {"key": "cursor_up", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_up"},
    "move down": {"key": "cursor_down", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_down"},
    "move left": {"key": "cursor_left", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_left"},
    "move right": {"key": "cursor_right", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_right"},
    "cursor up": {"key": "cursor_up", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_up"},
    "cursor down": {"key": "cursor_down", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_down"},
    "cursor left": {"key": "cursor_left", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_left"},
    "cursor right": {"key": "cursor_right", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_right"},
    "change language to python": {"key": "lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "python"},
    "change language to java": {"key": "lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "java"},
    "change language to c plus plus": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "change language to cpp": {"key": "lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "change_lang", "target_lang": "cpp"},
    "run code": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "execute code": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "run program": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "execute program": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "start program": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "compile code": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "compile": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "save code": {"key": "save_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "save"},
    "save program": {"key": "save_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "save"},
    "save file": {"key": "save_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "save"},
    "clear code": {"key": "clear_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear"},
    "clear compiler": {"key": "clear_compiler", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear"},
    "clear editor": {"key": "clear_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear"},
    "clear output": {"key": "clear_terminal", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_terminal"},
    "remove output": {"key": "clear_terminal", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_terminal"},
    "erase output": {"key": "clear_terminal", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_terminal"},
    "focus compiler": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "focus input": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "clear terminal": {"key": "clear_terminal", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_terminal"},
    "new file": {"key": "new_file", "category": "Compiler", "action": "compiler_cmd", "command_type": "new_file"},
    "open file": {"key": "open_history", "category": "Compiler", "action": "compiler_cmd", "command_type": "open_history"},
    "undo": {"key": "undo", "category": "System", "action": "sys_cmd", "command_type": "undo"},
    "redo": {"key": "redo", "category": "System", "action": "sys_cmd", "command_type": "redo"},
    "copy code": {"key": "copy_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "copy"},
    "copy": {"key": "copy_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "copy"},
    "cut": {"key": "cut_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "cut"},
    "cut code": {"key": "cut_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "cut"},
    "paste clipboard": {"key": "paste", "category": "Compiler", "action": "compiler_cmd", "command_type": "paste"},
    "paste code": {"key": "paste", "category": "Compiler", "action": "compiler_cmd", "command_type": "paste"},
    "paste": {"key": "paste", "category": "Compiler", "action": "compiler_cmd", "command_type": "paste"},
    "select all": {"key": "select_all", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_all"},
    "open code history": {"key": "open_history", "category": "Compiler", "action": "compiler_cmd", "command_type": "open_history"},
    "find": {"key": "find_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "find"},
    "replace": {"key": "replace_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "replace"},
    "duplicate line": {"key": "duplicate_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "duplicate_line"},
    "move line up": {"key": "move_line_up", "category": "Compiler", "action": "compiler_cmd", "command_type": "move_line_up"},
    "move line down": {"key": "move_line_down", "category": "Compiler", "action": "compiler_cmd", "command_type": "move_line_down"},
    "join lines": {"key": "join_lines", "category": "Compiler", "action": "compiler_cmd", "command_type": "join_lines"},
    "split line": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},
    "go to definition": {"key": "goto_definition", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_definition"},
    "find references": {"key": "find_references", "category": "Compiler", "action": "compiler_cmd", "command_type": "find_references"},
    "find symbol": {"key": "find_symbol", "category": "Compiler", "action": "compiler_cmd", "command_type": "find_symbol"},
    "comment line": {"key": "comment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "comment_line"},
    "comment": {"key": "comment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "comment_line"},
    "uncomment line": {"key": "uncomment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "uncomment_line"},
    "uncomment": {"key": "uncomment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "uncomment_line"},
    "indent": {"key": "indent", "category": "Compiler", "action": "compiler_cmd", "command_type": "indent"},
    "increase indent": {"key": "indent", "category": "Compiler", "action": "compiler_cmd", "command_type": "indent"},
    "decrease indent": {"key": "unindent", "category": "Compiler", "action": "compiler_cmd", "command_type": "unindent"},
    "unindent": {"key": "unindent", "category": "Compiler", "action": "compiler_cmd", "command_type": "unindent"},
    "toggle comment": {"key": "comment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "comment_line"},
    "comment selection": {"key": "comment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "comment_line"},
    "uncomment selection": {"key": "uncomment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "uncomment_line"},
    "fold": {"key": "fold_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "fold"},
    "unfold": {"key": "unfold_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "unfold"},
    "collapse": {"key": "fold_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "fold"},
    "expand": {"key": "unfold_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "unfold"},
    "collapse all": {"key": "fold_all", "category": "Compiler", "action": "compiler_cmd", "command_type": "fold_all"},
    "expand all": {"key": "unfold_all", "category": "Compiler", "action": "compiler_cmd", "command_type": "unfold_all"},
    "show output": {"key": "show_output", "category": "Compiler", "action": "compiler_cmd", "command_type": "show_output"},
    "hide output": {"key": "hide_output", "category": "Compiler", "action": "compiler_cmd", "command_type": "hide_output"},
    "stop execution": {"key": "stop_execution", "category": "Compiler", "action": "compiler_cmd", "command_type": "stop_execution"},
    "restart": {"key": "new_file", "category": "Compiler", "action": "compiler_cmd", "command_type": "new_file"},
    "save as": {"key": "save_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "save"},
    "close file": {"key": "new_file", "category": "Compiler", "action": "compiler_cmd", "command_type": "new_file"},
    "start dictation": {"key": "start_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "start"},
    "stop dictation": {"key": "stop_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "stop"},
    "pause dictation": {"key": "pause_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "pause"},
    "resume dictation": {"key": "resume_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "resume"},

    # Task 6: Smart Offline Compiler Diagnostics Commands
    "show errors": {"key": "show_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "show_diagnostics"},
    "show diagnostics": {"key": "show_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "show_diagnostics"},
    "hide errors": {"key": "hide_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "hide_diagnostics"},
    "hide diagnostics": {"key": "hide_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "hide_diagnostics"},
    "next error": {"key": "next_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "next_diagnostic"},
    "previous error": {"key": "prev_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "prev_diagnostic"},
    "prev error": {"key": "prev_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "prev_diagnostic"},
    "go to error": {"key": "goto_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_diagnostic"},
    "jump to error": {"key": "goto_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_diagnostic"},
    "explain error": {"key": "explain_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "explain_diagnostic"},
    "clear diagnostics": {"key": "clear_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_diagnostics"},
    "compile again": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "recompile": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "format code": {"key": "format_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "format_code"},
    "beautify code": {"key": "format_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "format_code"},
    "copy code": {"key": "copy_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "copy_code"},

    # 4. Gemini AI Programming Assistant Commands
    "debug code": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "debug using ai": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "fix code": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "analyze error": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "generate fix": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "ai debug": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "debug program": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "fix errors": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},

    "show suggestion": {"key": "ai_show", "category": "AI", "action": "ai_cmd", "command_type": "show_suggestion"},
    "show ai debug": {"key": "ai_show", "category": "AI", "action": "ai_cmd", "command_type": "show_suggestion"},

    "apply fix": {"key": "ai_apply_fix", "category": "AI", "action": "ai_cmd", "command_type": "apply_fix"},
    "apply changes": {"key": "ai_apply_fix", "category": "AI", "action": "ai_cmd", "command_type": "apply_fix"},
    "implement changes": {"key": "ai_apply_fix", "category": "AI", "action": "ai_cmd", "command_type": "apply_fix"},
    "use fix": {"key": "ai_apply_fix", "category": "AI", "action": "ai_cmd", "command_type": "apply_fix"},
    "replace code": {"key": "ai_apply_fix", "category": "AI", "action": "ai_cmd", "command_type": "apply_fix"},
    "accept suggestion": {"key": "ai_apply_fix", "category": "AI", "action": "ai_cmd", "command_type": "apply_fix"},

    "dismiss suggestion": {"key": "ai_hide", "category": "AI", "action": "ai_cmd", "command_type": "hide_suggestion"},
    "hide ai debug": {"key": "ai_hide", "category": "AI", "action": "ai_cmd", "command_type": "hide_suggestion"},
    "explain code": {"key": "ai_explain", "category": "AI", "action": "ai_cmd", "command_type": "explain"},
    "explain program": {"key": "ai_explain", "category": "AI", "action": "ai_cmd", "command_type": "explain"},
    "explain this program": {"key": "ai_explain", "category": "AI", "action": "ai_cmd", "command_type": "explain"},
    "optimize code": {"key": "ai_optimize", "category": "AI", "action": "ai_cmd", "command_type": "optimize"},
    "optimize program": {"key": "ai_optimize", "category": "AI", "action": "ai_cmd", "command_type": "optimize"},
    "analyze complexity": {"key": "ai_complexity", "category": "AI", "action": "ai_cmd", "command_type": "complexity"},
    "complexity analysis": {"key": "ai_complexity", "category": "AI", "action": "ai_cmd", "command_type": "complexity"},
    "open ai assistant": {"key": "ai_open", "category": "AI", "action": "ai_cmd", "command_type": "open_panel"},
    "open ai panel": {"key": "ai_open", "category": "AI", "action": "ai_cmd", "command_type": "open_panel"},
    "go to ai assistant": {"key": "ai_open", "category": "AI", "action": "navigate", "target": "/compiler"},
    "close ai assistant": {"key": "ai_close", "category": "AI", "action": "ai_cmd", "command_type": "close_panel"},
    "close ai panel": {"key": "ai_close", "category": "AI", "action": "ai_cmd", "command_type": "close_panel"},
    "clear ai chat": {"key": "ai_clear", "category": "AI", "action": "ai_cmd", "command_type": "clear_chat"},

    # 5. Interactive Smart Whiteboard Commands
    "open whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "open white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "go to whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "go to white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "show whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "show white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "start whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "start white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "launch whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "launch white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "whiteboard mode": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "white board mode": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "display whiteboard": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "display white board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "open board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "board": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "open canvas": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "start canvas": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "show canvas": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard", "command_type": "open_whiteboard"},
    "close whiteboard": {"key": "close_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/dashboard"},
    "pen mode": {"key": "wb_pen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_pen"},
    "pen": {"key": "wb_pen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_pen"},
    "select pen": {"key": "wb_pen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_pen"},
    "marker mode": {"key": "wb_marker", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_marker"},
    "marker": {"key": "wb_marker", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_marker"},
    "highlighter mode": {"key": "wb_highlighter", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_highlighter"},
    "highlighter": {"key": "wb_highlighter", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_highlighter"},
    "eraser mode": {"key": "wb_eraser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_eraser"},
    "eraser": {"key": "wb_eraser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_eraser"},
    "select eraser": {"key": "wb_eraser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_eraser"},
    "draw rectangle": {"key": "wb_rect", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_rect"},
    "rectangle": {"key": "wb_rect", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_rect"},
    "draw circle": {"key": "wb_circle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_circle"},
    "circle": {"key": "wb_circle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_circle"},
    "draw triangle": {"key": "wb_triangle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_triangle"},
    "triangle": {"key": "wb_triangle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_triangle"},
    "draw line": {"key": "wb_line", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_line"},
    "line": {"key": "wb_line", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_line"},
    "draw arrow": {"key": "wb_arrow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_arrow"},
    "arrow": {"key": "wb_arrow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_arrow"},
    "insert text": {"key": "wb_text", "category": "Whiteboard", "action": "wb_cmd", "command_type": "add_text"},
    "text mode": {"key": "wb_text", "category": "Whiteboard", "action": "wb_cmd", "command_type": "add_text"},
    "text": {"key": "wb_text", "category": "Whiteboard", "action": "wb_cmd", "command_type": "add_text"},
    "add text": {"key": "wb_text", "category": "Whiteboard", "action": "wb_cmd", "command_type": "add_text"},
    "clear board": {"key": "wb_clear", "category": "Whiteboard", "action": "wb_cmd", "command_type": "clear"},
    "clear canvas": {"key": "wb_clear", "category": "Whiteboard", "action": "wb_cmd", "command_type": "clear"},
    "clear whiteboard": {"key": "wb_clear", "category": "Whiteboard", "action": "wb_cmd", "command_type": "clear"},
    "clear scene": {"key": "wb_clear", "category": "Whiteboard", "action": "wb_cmd", "command_type": "clear"},
    "save drawing": {"key": "wb_save", "category": "Whiteboard", "action": "wb_cmd", "command_type": "save"},
    "save whiteboard": {"key": "wb_save", "category": "Whiteboard", "action": "wb_cmd", "command_type": "save"},
    "save board": {"key": "wb_save", "category": "Whiteboard", "action": "wb_cmd", "command_type": "save"},
    "export png": {"key": "wb_export_png", "category": "Whiteboard", "action": "wb_cmd", "command_type": "export_png"},
    "export svg": {"key": "wb_export_svg", "category": "Whiteboard", "action": "wb_cmd", "command_type": "export_svg"},
    "export pdf": {"key": "wb_export_pdf", "category": "Whiteboard", "action": "wb_cmd", "command_type": "export_pdf"},
    "export json": {"key": "wb_export_json", "category": "Whiteboard", "action": "wb_cmd", "command_type": "export_json"},
    "reset canvas": {"key": "wb_reset_zoom", "category": "Whiteboard", "action": "wb_cmd", "command_type": "reset_zoom"},
    "reset zoom": {"key": "wb_reset_zoom", "category": "Whiteboard", "action": "wb_cmd", "command_type": "reset_zoom"},
    "whiteboard fullscreen": {"key": "wb_fullscreen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "fullscreen"},
    "fullscreen whiteboard": {"key": "wb_fullscreen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "fullscreen"},
    "fullscreen canvas": {"key": "wb_fullscreen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "fullscreen"},
    "whiteboard minimize": {"key": "wb_minimize", "category": "Whiteboard", "action": "wb_cmd", "command_type": "minimize"},
    "minimize whiteboard": {"key": "wb_minimize", "category": "Whiteboard", "action": "wb_cmd", "command_type": "minimize"},
    "draw diamond": {"key": "wb_diamond", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_diamond"},
    "diamond": {"key": "wb_diamond", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_diamond"},
    "draw star": {"key": "wb_star", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_star"},
    "star": {"key": "wb_star", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_star"},
    "laser pointer": {"key": "wb_laser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_laser"},
    "laser": {"key": "wb_laser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_laser"},
    "toggle grid": {"key": "wb_grid", "category": "Whiteboard", "action": "wb_cmd", "command_type": "toggle_grid"},
    "grid mode": {"key": "wb_grid", "category": "Whiteboard", "action": "wb_cmd", "command_type": "toggle_grid"},
    "chalkboard mode": {"key": "wb_chalkboard", "category": "Whiteboard", "action": "wb_cmd", "command_type": "chalkboard"},
    "chalkboard": {"key": "wb_chalkboard", "category": "Whiteboard", "action": "wb_cmd", "command_type": "chalkboard"},
    "change color to red": {"key": "wb_color_red", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ef4444"},
    "change color red": {"key": "wb_color_red", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ef4444"},
    "color red": {"key": "wb_color_red", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ef4444"},
    "red color": {"key": "wb_color_red", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ef4444"},
    "change color to blue": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "change color blue": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "color blue": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "blue color": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "change color to green": {"key": "wb_color_green", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#22c55e"},
    "change color green": {"key": "wb_color_green", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#22c55e"},
    "color green": {"key": "wb_color_green", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#22c55e"},
    "green color": {"key": "wb_color_green", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#22c55e"},
    "change color to black": {"key": "wb_color_black", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#000000"},
    "change color black": {"key": "wb_color_black", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#000000"},
    "color black": {"key": "wb_color_black", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#000000"},
    "black color": {"key": "wb_color_black", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#000000"},
    "change color to yellow": {"key": "wb_color_yellow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#eab308"},
    "change color yellow": {"key": "wb_color_yellow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#eab308"},
    "color yellow": {"key": "wb_color_yellow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#eab308"},
    "yellow color": {"key": "wb_color_yellow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#eab308"},
    "change color to purple": {"key": "wb_color_purple", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#a855f7"},
    "change color purple": {"key": "wb_color_purple", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#a855f7"},
    "color purple": {"key": "wb_color_purple", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#a855f7"},
    "change color to orange": {"key": "wb_color_orange", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#f97316"},
    "change color orange": {"key": "wb_color_orange", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#f97316"},
    "color orange": {"key": "wb_color_orange", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#f97316"},
    "change color to white": {"key": "wb_color_white", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ffffff"},
    "change color white": {"key": "wb_color_white", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ffffff"},
    "color white": {"key": "wb_color_white", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ffffff"},
    "white color": {"key": "wb_color_white", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ffffff"},
    "increase brush size": {"key": "wb_increase_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "increase_brush"},
    "increase brush": {"key": "wb_increase_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "increase_brush"},
    "thicker brush": {"key": "wb_increase_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "increase_brush"},
    "thicker pen": {"key": "wb_increase_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "increase_brush"},
    "decrease brush size": {"key": "wb_decrease_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "decrease_brush"},
    "decrease brush": {"key": "wb_decrease_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "decrease_brush"},
    "thinner brush": {"key": "wb_decrease_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "decrease_brush"},
    "thinner pen": {"key": "wb_decrease_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "decrease_brush"},

    # 6. Dictation Mode Commands
    "start dictation": {"key": "start_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "start"},
    "begin dictation": {"key": "start_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "start"},
    "dictation mode": {"key": "start_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "start"},
    "stop dictation": {"key": "stop_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "stop"},
    "end dictation": {"key": "stop_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "stop"},
    "exit dictation": {"key": "stop_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "stop"},

    # 7. Session Commands
    "save session": {"key": "save_session", "category": "Session", "action": "session_cmd", "command_type": "save_session"},
    "restore session": {"key": "restore_session", "category": "Session", "action": "session_cmd", "command_type": "restore_session"},
    "create backup": {"key": "create_backup", "category": "Session", "action": "session_cmd", "command_type": "create_backup"},
    "restore backup": {"key": "restore_backup", "category": "Session", "action": "session_cmd", "command_type": "restore_backup"},
    "generate report": {"key": "generate_report", "category": "Session", "action": "session_cmd", "command_type": "generate_report"},
    "download report": {"key": "download_report", "category": "Session", "action": "session_cmd", "command_type": "download_report"},
    "show session history": {"key": "session_history", "category": "Session", "action": "session_cmd", "command_type": "session_history"},
    "open reports": {"key": "open_reports", "category": "Session", "action": "navigate", "target": "/session#reports"},
    "open analytics": {"key": "open_analytics", "category": "Session", "action": "navigate", "target": "/session#analytics"},
    "end session": {"key": "end_session", "category": "Session", "action": "session_cmd", "command_type": "end_session"},

    # 8. System & Help Commands
    "help": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},
    "show help": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},
    "show commands": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},
    "voice commands": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},
    "voice help": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},
    "commands help": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},
    "what is my current module": {"key": "curr_module", "category": "System", "action": "sys_cmd", "command_type": "current_module"},
    "current module": {"key": "curr_module", "category": "System", "action": "sys_cmd", "command_type": "current_module"},

    # 9. Theme Commands
    "dark mode": {"key": "dark_mode", "category": "Theme", "action": "theme_change", "theme": "dark"},
    "light mode": {"key": "light_mode", "category": "Theme", "action": "theme_change", "theme": "light"},
    "toggle theme": {"key": "toggle_theme", "category": "Theme", "action": "theme_change", "theme": "toggle"}
}

WORD_TO_NUM = {
    "one": 1, "first": 1, "two": 2, "second": 2, "three": 3, "third": 3,
    "four": 4, "fourth": 4, "five": 5, "fifth": 5, "six": 6, "sixth": 6,
    "seven": 7, "seventh": 7, "eight": 8, "eighth": 8, "nine": 9, "ninth": 9,
    "ten": 10, "tenth": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "twenty one": 21,
    "twenty two": 22, "twenty three": 23, "twenty four": 24, "twenty five": 25,
    "thirty": 30, "thirty five": 35, "forty": 40, "forty five": 45,
    "fifty": 50, "sixty": 60, "seventy": 70, "seventy five": 75,
    "eighty": 80, "ninety": 90, "hundred": 100, "one hundred": 100
}

# ─── Pre-compiled Fast Hash Lookups & Regex Engines ───────────
_RE_PUNCT = re.compile(r'[^\w\s]')
_RE_SPACES = re.compile(r'\s+')
_RE_PAGE_JUMP = re.compile(r'\b(?:go to page|go page|page|slide|go to slide|go slide)\s+(\w+|\d+)\b', re.IGNORECASE)
_RE_FILLERS = re.compile(r'\b(the|a|an|please|to|my|me|can you|could you|would you|now|for me|just|okay|ok|hey|so|yeah|yes|yep|right|um|uh|er|ah|well|like|and|sir|guys|hello|hi)\b', re.IGNORECASE)

# Build Fast O(1) Hash Map Index for All Predefined Commands & Common Synonyms
_EXACT_COMMAND_INDEX = {}
_FILLER_STRIPPED_INDEX = {}
_SORTED_COMMAND_PHRASES = []

def _build_command_indices():
    global _EXACT_COMMAND_INDEX, _FILLER_STRIPPED_INDEX, _SORTED_COMMAND_PHRASES
    exact_map = {}
    filler_map = {}
    
    for phrase, info in PREDEFINED_COMMANDS.items():
        norm = phrase.lower().strip()
        norm = norm.replace('c++', 'c plus plus').replace('c ++', 'c plus plus')
        norm = _RE_PUNCT.sub('', norm)
        norm = _RE_SPACES.sub(' ', norm).strip()
        
        entry = dict(info)
        entry["phrase"] = phrase
        exact_map[norm] = entry
        
        stripped = _RE_FILLERS.sub(' ', norm)
        stripped = _RE_SPACES.sub(' ', stripped).strip()
        if stripped and stripped not in filler_map:
            filler_map[stripped] = entry
            
    _EXACT_COMMAND_INDEX = exact_map
    _FILLER_STRIPPED_INDEX = filler_map
    _SORTED_COMMAND_PHRASES = sorted(exact_map.keys(), key=len, reverse=True)

_build_command_indices()

def validate_command(command_text):
    """Validate recognized command length and basic text sanity."""
    if not command_text or not isinstance(command_text, str):
        return False, "Empty or invalid voice input."
    if len(command_text) > Config.MAX_COMMAND_LENGTH:
        return False, f"Command exceeds max length of {Config.MAX_COMMAND_LENGTH} characters."
    return True, None

# ─── Task 8 & 10: ML Intent to Action Mapping ──────────────────
INTENT_TO_COMMAND_MAP = {
    # 1. Dashboard & Global Navigation
    "OPEN_DASHBOARD": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},
    "OPEN_PROFILE": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "OPEN_SETTINGS": {"key": "open_profile", "category": "Dashboard", "action": "navigate", "target": "/profile"},
    "OPEN_SESSION": {"key": "open_session", "category": "Dashboard", "action": "navigate", "target": "/session_view"},
    "LOGOUT": {"key": "logout", "category": "Dashboard", "action": "navigate", "target": "/logout"},
    "LOGIN": {"key": "login", "category": "Authentication", "action": "auth_cmd", "command_type": "login"},
    "VOICE_AUTH": {"key": "verify_voice", "category": "Authentication", "action": "auth_cmd", "command_type": "verify_voice"},
    "CANCEL": {"key": "cancel", "category": "System", "action": "sys_cmd", "command_type": "cancel"},
    "CONFIRM_YES": {"key": "confirm_yes", "category": "System", "action": "confirm_yes"},
    "CONFIRM_NO": {"key": "confirm_no", "category": "System", "action": "confirm_no"},
    "GO_BACK": {"key": "back", "category": "System", "action": "sys_cmd", "command_type": "back"},
    "REFRESH_PAGE": {"key": "refresh", "category": "System", "action": "sys_cmd", "command_type": "refresh"},
    "DARK_MODE": {"key": "dark_mode", "category": "Theme", "action": "theme_change", "theme": "dark"},
    "LIGHT_MODE": {"key": "light_mode", "category": "Theme", "action": "theme_change", "theme": "light"},
    "FULLSCREEN": {"key": "fullscreen", "category": "System", "action": "sys_cmd", "command_type": "fullscreen"},
    "EXIT_FULLSCREEN": {"key": "exit_fullscreen", "category": "System", "action": "sys_cmd", "command_type": "exit_fullscreen"},
    "HELP": {"key": "show_help", "category": "System", "action": "sys_cmd", "command_type": "show_help"},

    # Task 10: General UI & Window Commands
    "OPEN_VOICE_COMMANDS": {"key": "open_voice_commands", "category": "System", "action": "sidebar_cmd", "command_type": "open_sidebar"},
    "CLOSE_VOICE_COMMANDS": {"key": "close_voice_commands", "category": "System", "action": "sidebar_cmd", "command_type": "close_sidebar"},
    "SCROLL_UP": {"key": "scroll_up", "category": "System", "action": "sys_cmd", "command_type": "scroll_up"},
    "SCROLL_DOWN": {"key": "scroll_down", "category": "System", "action": "sys_cmd", "command_type": "scroll_down"},
    "PAGE_UP": {"key": "page_up", "category": "System", "action": "sys_cmd", "command_type": "page_up"},
    "PAGE_DOWN": {"key": "page_down", "category": "System", "action": "sys_cmd", "command_type": "page_down"},
    "WINDOW_MINIMIZE": {"key": "window_minimize", "category": "System", "action": "sys_cmd", "command_type": "window_minimize"},
    "WINDOW_MAXIMIZE": {"key": "window_maximize", "category": "System", "action": "sys_cmd", "command_type": "window_maximize"},
    "CLOSE_WINDOW": {"key": "close_window", "category": "System", "action": "sys_cmd", "command_type": "close_window"},
    "EXIT_MODULE": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},

    # 2. Presentation
    "OPEN_PRESENTATION": {"key": "open_presentation", "category": "Presentation", "action": "navigate", "target": "/dashboard"},
    "NEXT_SLIDE": {"key": "pres_next", "category": "Presentation", "action": "pres_cmd", "command_type": "next_page"},
    "PREVIOUS_SLIDE": {"key": "pres_prev", "category": "Presentation", "action": "pres_cmd", "command_type": "prev_page"},
    "FIRST_SLIDE": {"key": "pres_first", "category": "Presentation", "action": "pres_cmd", "command_type": "first_page"},
    "LAST_SLIDE": {"key": "pres_last", "category": "Presentation", "action": "pres_cmd", "command_type": "last_page"},
    "OPEN_PDF": {"key": "pres_upload_pdf", "category": "Presentation", "action": "pres_cmd", "command_type": "upload"},
    "OPEN_PPT": {"key": "pres_upload_ppt", "category": "Presentation", "action": "pres_cmd", "command_type": "upload"},
    "ZOOM_IN": {"key": "pres_zoom_in", "category": "Presentation", "action": "pres_cmd", "command_type": "zoom_in"},
    "ZOOM_OUT": {"key": "pres_zoom_out", "category": "Presentation", "action": "pres_cmd", "command_type": "zoom_out"},
    "FIT_WIDTH": {"key": "pres_fit_width", "category": "Presentation", "action": "pres_cmd", "command_type": "fit_width"},
    "UPLOAD_PRESENTATION": {"key": "pres_upload", "category": "Presentation", "action": "pres_cmd", "command_type": "upload"},
    "DELETE_PRESENTATION": {"key": "pres_delete", "category": "Presentation", "action": "pres_cmd", "command_type": "delete"},
    "GOTO_SLIDE": {"key": "go_to_page", "category": "Presentation", "action": "slide_nav", "command_type": "go_to_page"},
    "CLOSE_PRESENTATION": {"key": "open_dashboard", "category": "Dashboard", "action": "navigate", "target": "/dashboard"},

    # 3. Compiler Execution & Languages
    "OPEN_COMPILER": {"key": "open_compiler", "category": "Compiler", "action": "navigate", "target": "/dashboard#compiler-section"},
    "RUN_CODE": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "COMPILE_CODE": {"key": "run_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "run"},
    "DEBUG_CODE": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "SAVE_CODE": {"key": "save_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "save"},
    "SAVE_FILE": {"key": "save_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "save"},
    "NEW_FILE": {"key": "new_file", "category": "Compiler", "action": "compiler_cmd", "command_type": "new_file"},
    "OPEN_FILE": {"key": "open_history", "category": "Compiler", "action": "compiler_cmd", "command_type": "open_history"},
    "CLEAR_CODE": {"key": "clear_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear"},
    "CLEAR_TERMINAL": {"key": "clear_terminal", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_terminal"},
    "CLEAR_OUTPUT": {"key": "clear_terminal", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_terminal"},
    "SHOW_OUTPUT": {"key": "show_output", "category": "Compiler", "action": "compiler_cmd", "command_type": "show_output"},
    "HIDE_OUTPUT": {"key": "hide_output", "category": "Compiler", "action": "compiler_cmd", "command_type": "hide_output"},
    "STOP_EXECUTION": {"key": "stop_execution", "category": "Compiler", "action": "compiler_cmd", "command_type": "stop_execution"},
    "OPEN_CODE_HISTORY": {"key": "open_history", "category": "Compiler", "action": "compiler_cmd", "command_type": "open_history"},
    "SELECT_PYTHON": {"key": "set_lang_python", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "python"},
    "SELECT_JAVA": {"key": "set_lang_java", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "java"},
    "SELECT_CPP": {"key": "set_lang_cpp", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "cpp"},
    "SELECT_C": {"key": "set_lang_c", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "c"},
    "SELECT_CSHARP": {"key": "set_lang_csharp", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "csharp"},
    "SELECT_JS": {"key": "set_lang_js", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "javascript"},
    "SELECT_TS": {"key": "set_lang_ts", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "typescript"},
    "SELECT_HTML": {"key": "set_lang_html", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "html"},
    "SELECT_CSS": {"key": "set_lang_css", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "css"},
    "SELECT_JSON": {"key": "set_lang_json", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "json"},
    "SELECT_SQL": {"key": "set_lang_sql", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "sql"},
    "SELECT_GO": {"key": "set_lang_go", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "go"},
    "SELECT_RUST": {"key": "set_lang_rust", "category": "Compiler", "action": "compiler_cmd", "command_type": "set_lang", "language": "rust"},
    "START_DICTATION": {"key": "start_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "start"},
    "STOP_DICTATION": {"key": "stop_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "stop"},
    "PAUSE_DICTATION": {"key": "pause_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "pause"},
    "RESUME_DICTATION": {"key": "resume_dictation", "category": "Dictation", "action": "dictation_cmd", "command_type": "resume"},

    # 4. Diagnostics
    "SHOW_DIAGNOSTICS": {"key": "show_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "show_diagnostics"},
    "SHOW_ERRORS": {"key": "show_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "show_diagnostics"},
    "HIDE_DIAGNOSTICS": {"key": "hide_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "hide_diagnostics"},
    "NEXT_DIAGNOSTIC": {"key": "next_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "next_diagnostic"},
    "NEXT_ERROR": {"key": "next_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "next_diagnostic"},
    "PREV_DIAGNOSTIC": {"key": "prev_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "prev_diagnostic"},
    "PREVIOUS_ERROR": {"key": "prev_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "prev_diagnostic"},
    "GOTO_DIAGNOSTIC": {"key": "goto_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_diagnostic"},
    "GOTO_ERROR": {"key": "goto_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_diagnostic"},
    "EXPLAIN_DIAGNOSTIC": {"key": "explain_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "explain_diagnostic"},
    "EXPLAIN_ERROR": {"key": "explain_diagnostic", "category": "Compiler", "action": "compiler_cmd", "command_type": "explain_diagnostic"},
    "CLEAR_DIAGNOSTICS": {"key": "clear_diagnostics", "category": "Compiler", "action": "compiler_cmd", "command_type": "clear_diagnostics"},

    # 5. Task 10: Advanced Monaco Editor Actions
    # Cursor Movement
    "CURSOR_LEFT": {"key": "cursor_left", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_left"},
    "CURSOR_RIGHT": {"key": "cursor_right", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_right"},
    "CURSOR_UP": {"key": "cursor_up", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_up"},
    "CURSOR_DOWN": {"key": "cursor_down", "category": "Compiler", "action": "compiler_cmd", "command_type": "cursor_down"},
    "NEXT_LINE": {"key": "next_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "next_line"},
    "PREV_LINE": {"key": "prev_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "prev_line"},
    "CURSOR_LINE_START": {"key": "cursor_line_start", "category": "Compiler", "action": "compiler_cmd", "command_type": "line_start"},
    "CURSOR_LINE_END": {"key": "cursor_line_end", "category": "Compiler", "action": "compiler_cmd", "command_type": "line_end"},
    "CURSOR_TOP": {"key": "cursor_top", "category": "Compiler", "action": "compiler_cmd", "command_type": "file_top"},
    "CURSOR_BOTTOM": {"key": "cursor_bottom", "category": "Compiler", "action": "compiler_cmd", "command_type": "file_bottom"},
    "GOTO_LINE": {"key": "goto_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_line"},

    # Selection
    "SELECT_ALL": {"key": "select_all", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_all"},
    "SELECT_WORD": {"key": "select_word", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_word"},
    "SELECT_LINE": {"key": "select_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_line"},
    "SELECT_CURRENT_LINE": {"key": "select_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_line"},
    "SELECT_PREV_WORD": {"key": "select_prev_word", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_prev_word"},
    "SELECT_NEXT_WORD": {"key": "select_next_word", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_next_word"},
    "SELECT_PARAGRAPH": {"key": "select_paragraph", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_paragraph"},
    "SELECT_FUNCTION": {"key": "select_function", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_function"},
    "SELECT_CLASS": {"key": "select_class", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_class"},
    "SELECT_BLOCK": {"key": "select_block", "category": "Compiler", "action": "compiler_cmd", "command_type": "select_block"},

    # Editing & Clipboard
    "UNDO": {"key": "undo", "category": "Compiler", "action": "compiler_cmd", "command_type": "undo"},
    "REDO": {"key": "redo", "category": "Compiler", "action": "compiler_cmd", "command_type": "redo"},
    "COPY": {"key": "copy", "category": "Compiler", "action": "compiler_cmd", "command_type": "copy"},
    "CUT": {"key": "cut", "category": "Compiler", "action": "compiler_cmd", "command_type": "cut"},
    "PASTE": {"key": "paste", "category": "Compiler", "action": "compiler_cmd", "command_type": "paste"},
    "DELETE_LINE": {"key": "delete_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "delete_line"},
    "DELETE_WORD": {"key": "delete_word", "category": "Compiler", "action": "compiler_cmd", "command_type": "delete_word"},
    "DELETE_CHAR": {"key": "delete_char", "category": "Compiler", "action": "compiler_cmd", "command_type": "delete_char"},
    "DELETE_SELECTION": {"key": "delete_selection", "category": "Compiler", "action": "compiler_cmd", "command_type": "delete_selection"},
    "DUPLICATE_LINE": {"key": "duplicate_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "duplicate_line"},
    "DUPLICATE_SELECTION": {"key": "duplicate_selection", "category": "Compiler", "action": "compiler_cmd", "command_type": "duplicate_selection"},
    "MOVE_LINE_UP": {"key": "move_line_up", "category": "Compiler", "action": "compiler_cmd", "command_type": "move_line_up"},
    "MOVE_LINE_DOWN": {"key": "move_line_down", "category": "Compiler", "action": "compiler_cmd", "command_type": "move_line_down"},
    "JOIN_LINES": {"key": "join_lines", "category": "Compiler", "action": "compiler_cmd", "command_type": "join_lines"},
    "SPLIT_LINE": {"key": "split_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "split_line"},

    # Navigation & Formatting
    "FIND": {"key": "find_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "find"},
    "FIND_CODE": {"key": "find_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "find"},
    "REPLACE": {"key": "replace_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "replace"},
    "REPLACE_CODE": {"key": "replace_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "replace"},
    "COMMENT_LINE": {"key": "comment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "comment_line"},
    "UNCOMMENT_LINE": {"key": "uncomment_line", "category": "Compiler", "action": "compiler_cmd", "command_type": "uncomment_line"},
    "TOGGLE_BLOCK_COMMENT": {"key": "toggle_block_comment", "category": "Compiler", "action": "compiler_cmd", "command_type": "toggle_block_comment"},
    "INDENT": {"key": "indent", "category": "Compiler", "action": "compiler_cmd", "command_type": "indent"},
    "UNINDENT": {"key": "unindent", "category": "Compiler", "action": "compiler_cmd", "command_type": "unindent"},
    "OUTDENT": {"key": "unindent", "category": "Compiler", "action": "compiler_cmd", "command_type": "unindent"},
    "FORMAT_CODE": {"key": "format_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "format"},
    "FOLD_CODE": {"key": "fold_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "fold"},
    "UNFOLD_CODE": {"key": "unfold_code", "category": "Compiler", "action": "compiler_cmd", "command_type": "unfold"},
    "GO_TO_DEFINITION": {"key": "goto_definition", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_definition"},
    "GO_TO_DECLARATION": {"key": "goto_declaration", "category": "Compiler", "action": "compiler_cmd", "command_type": "goto_declaration"},
    "FIND_REFERENCES": {"key": "find_references", "category": "Compiler", "action": "compiler_cmd", "command_type": "find_references"},
    "FIND_SYMBOL": {"key": "find_symbol", "category": "Compiler", "action": "compiler_cmd", "command_type": "find_symbol"},

    # 6. AI Assistant
    "AI_DEBUG": {"key": "ai_debug", "category": "AI", "action": "ai_cmd", "command_type": "debug"},
    "AI_EXPLAIN": {"key": "ai_explain", "category": "AI", "action": "ai_cmd", "command_type": "explain"},
    "AI_OPTIMIZE": {"key": "ai_optimize", "category": "AI", "action": "ai_cmd", "command_type": "optimize"},
    "AI_COMPLEXITY": {"key": "ai_complexity", "category": "AI", "action": "ai_cmd", "command_type": "complexity"},
    "AI_OPEN": {"key": "ai_open", "category": "AI", "action": "ai_cmd", "command_type": "open_panel"},
    "AI_CLOSE": {"key": "ai_close", "category": "AI", "action": "ai_cmd", "command_type": "close_panel"},
    "AI_CLEAR": {"key": "ai_clear", "category": "AI", "action": "ai_cmd", "command_type": "clear_chat"},

    # 7. Whiteboard
    "OPEN_WHITEBOARD": {"key": "open_whiteboard", "category": "Whiteboard", "action": "navigate", "target": "/whiteboard"},
    "SELECT_PEN": {"key": "wb_pen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_pen"},
    "SELECT_BRUSH": {"key": "wb_marker", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_marker"},
    "ERASER": {"key": "wb_eraser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_eraser"},
    "DRAW_RECTANGLE": {"key": "wb_rect", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_rect"},
    "DRAW_CIRCLE": {"key": "wb_circle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_circle"},
    "DRAW_TRIANGLE": {"key": "wb_triangle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_triangle"},
    "DRAW_LINE": {"key": "wb_line", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_line"},
    "DRAW_ARROW": {"key": "wb_arrow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_arrow"},
    "INSERT_TEXT": {"key": "wb_text", "category": "Whiteboard", "action": "wb_cmd", "command_type": "add_text"},
    "CHANGE_COLOR": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "CHANGE_COLOR_RED": {"key": "wb_color_red", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ef4444"},
    "CHANGE_COLOR_BLUE": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "CHANGE_COLOR_GREEN": {"key": "wb_color_green", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#22c55e"},
    "CHANGE_COLOR_BLACK": {"key": "wb_color_black", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#000000"},
    "CHANGE_COLOR_YELLOW": {"key": "wb_color_yellow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#eab308"},
    "CHANGE_COLOR_PURPLE": {"key": "wb_color_purple", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#a855f7"},
    "CHANGE_COLOR_ORANGE": {"key": "wb_color_orange", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#f97316"},
    "CHANGE_COLOR_PINK": {"key": "wb_color_pink", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ec4899"},
    "CHANGE_COLOR_WHITE": {"key": "wb_color_white", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ffffff"},
    "BRUSH_SIZE_UP": {"key": "wb_increase_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "increase_brush"},
    "BRUSH_SIZE_DOWN": {"key": "wb_decrease_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "decrease_brush"},
    "CLEAR_BOARD": {"key": "wb_clear", "category": "Whiteboard", "action": "wb_cmd", "command_type": "clear"},
    "SAVE_BOARD": {"key": "wb_save", "category": "Whiteboard", "action": "wb_cmd", "command_type": "save"},
    "SELECT_OBJECT": {"key": "wb_select", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_select"},
    "DELETE_OBJECT": {"key": "wb_delete_obj", "category": "Whiteboard", "action": "wb_cmd", "command_type": "delete_selected"},

    # Legacy Synonyms
    "WB_PEN": {"key": "wb_pen", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_pen"},
    "WB_MARKER": {"key": "wb_marker", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_marker"},
    "WB_HIGHLIGHTER": {"key": "wb_highlighter", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_highlighter"},
    "WB_ERASER": {"key": "wb_eraser", "category": "Whiteboard", "action": "wb_cmd", "command_type": "tool_eraser"},
    "WB_RECT": {"key": "wb_rect", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_rect"},
    "WB_CIRCLE": {"key": "wb_circle", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_circle"},
    "WB_LINE": {"key": "wb_line", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_line"},
    "WB_ARROW": {"key": "wb_arrow", "category": "Whiteboard", "action": "wb_cmd", "command_type": "shape_arrow"},
    "WB_TEXT": {"key": "wb_text", "category": "Whiteboard", "action": "wb_cmd", "command_type": "add_text"},
    "WB_CLEAR": {"key": "wb_clear", "category": "Whiteboard", "action": "wb_cmd", "command_type": "clear"},
    "WB_SAVE": {"key": "wb_save", "category": "Whiteboard", "action": "wb_cmd", "command_type": "save"},
    "WB_EXPORT_PNG": {"key": "wb_export_png", "category": "Whiteboard", "action": "wb_cmd", "command_type": "export_png"},
    "WB_EXPORT_PDF": {"key": "wb_export_pdf", "category": "Whiteboard", "action": "wb_cmd", "command_type": "export_pdf"},
    "WB_RESET_ZOOM": {"key": "wb_reset_zoom", "category": "Whiteboard", "action": "wb_cmd", "command_type": "reset_zoom"},
    "WB_COLOR_RED": {"key": "wb_color_red", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ef4444"},
    "WB_COLOR_BLUE": {"key": "wb_color_blue", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#3b82f6"},
    "WB_COLOR_GREEN": {"key": "wb_color_green", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#22c55e"},
    "WB_COLOR_BLACK": {"key": "wb_color_black", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#000000"},
    "WB_COLOR_WHITE": {"key": "wb_color_white", "category": "Whiteboard", "action": "wb_cmd", "command_type": "change_color", "color": "#ffffff"},
    "WB_INCREASE_BRUSH": {"key": "wb_increase_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "increase_brush"},
    "WB_DECREASE_BRUSH": {"key": "wb_decrease_brush", "category": "Whiteboard", "action": "wb_cmd", "command_type": "decrease_brush"},

    # 8. Session
    "SAVE_SESSION": {"key": "save_session", "category": "Session", "action": "session_cmd", "command_type": "save_session"},
    "RESTORE_SESSION": {"key": "restore_session", "category": "Session", "action": "session_cmd", "command_type": "restore_session"},
    "CREATE_BACKUP": {"key": "create_backup", "category": "Session", "action": "session_cmd", "command_type": "create_backup"},
    "GENERATE_REPORT": {"key": "gen_report", "category": "Session", "action": "session_cmd", "command_type": "generate_report"}
}

def parse_command(raw_text):
    """
    Intelligent Hybrid Command Parser:
    1. Fast-Path LRU Cache (< 0.05ms)
    2. ML Intent Classification (TF-IDF + Logistic Regression, confidence >= 0.55)
    3. Fallback to Rule-Based O(1) Hash Map & Regex Router if confidence < 0.55
    4. Silent Zero-Freeze Handling with Structured Performance Logging.
    """
    if not raw_text:
        return None

    clean_text = raw_text.lower().strip()
    clean_text = clean_text.replace('c++', 'c plus plus').replace('c ++', 'c plus plus')
    clean_text = re.sub(r'\b(white\s+board|white-board|wait\s+board|waite\s+board)\b', 'whiteboard', clean_text)
    clean_text = re.sub(r'\b(mod|moad|mote|mood)\b', 'mode', clean_text)
    clean_text = re.sub(r'\b(c mode|c mod)\b', 'c plus plus mode', clean_text)
    clean_text = re.sub(r'\b(full screen|full-screen)\b', 'fullscreen', clean_text)
    clean_text = re.sub(r'\b(un full screen|unfullscreen|leave fullscreen|exit full screen)\b', 'exit fullscreen', clean_text)
    clean_text = _RE_PUNCT.sub(' ', clean_text)
    clean_text = _RE_SPACES.sub(' ', clean_text).strip()

    if not clean_text:
        return None

    # Step 0: Fast-Path LRU Cache (< 0.05ms)
    with _cache_lock:
        if clean_text in _COMMAND_CACHE:
            cached = _COMMAND_CACHE[clean_text].copy()
            log_voice_performance(clean_text, cached.get("ml_intent", "CACHE"), cached.get("ml_confidence", 1.0), False, 0.05, cached.get("category", "General"), True)
            return cached

    t0 = time.perf_counter()

    # Step 1: Rule-Based Direct O(1) Hash Map Lookup (< 0.05ms)
    if clean_text in _EXACT_COMMAND_INDEX:
        info = _EXACT_COMMAND_INDEX[clean_text].copy()
        info["ml_used"] = False
        dur = (time.perf_counter() - t0) * 1000.0
        log_voice_performance(clean_text, "RULE_EXACT", 1.0, True, dur, info.get("category", "General"), True)
        with _cache_lock:
            if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                _COMMAND_CACHE[clean_text] = info
        return info

    # Step 1.5: Multilingual Voice Command Mapping (Hindi/Marathi written in English + Fuzzy Pronunciation Tolerance)
    # Maps multilingual / noisy utterance to canonical English command to preserve the existing TF-IDF ML classifier
    canonical_text = clean_text
    multilingual_conf = None
    multilingual_key = None
    try:
        from backend.multilingual_commands import match_multilingual_command
        m_key, m_canonical, m_conf = match_multilingual_command(clean_text)
        if m_canonical:
            canonical_text = m_canonical
            multilingual_key = m_key
            multilingual_conf = m_conf
    except Exception as m_err:
        cmd_logger.debug(f"Multilingual matching exception: {m_err}")

    # Step 1.8: Dynamic Page / Slide Jump Patterns (e.g., 'go to page 3', 'slide 4', 'page two now')
    page_match = _RE_PAGE_JUMP.search(clean_text) or _RE_PAGE_JUMP.search(canonical_text)
    if page_match:
        val = page_match.group(1).lower()
        page_num = None
        if val.isdigit():
            page_num = int(val)
        elif val in WORD_TO_NUM:
            page_num = WORD_TO_NUM[val]

        if page_num is not None and page_num > 0:
            jump_info = {
                "key": "go_to_page",
                "category": "Presentation",
                "action": "slide_nav",
                "command_type": "go_to_page",
                "page": page_num,
                "phrase": f"go to page {page_num}",
                "ml_used": False
            }
            dur = (time.perf_counter() - t0) * 1000.0
            log_voice_performance(clean_text, "PAGE_JUMP", 1.0, True, dur, "Presentation", True)
            with _cache_lock:
                if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                    _COMMAND_CACHE[clean_text] = jump_info
            return jump_info

    # Step 2: ML Intent Classification (Fast in-memory prediction < 2ms)
    try:
        from ml.predict import predict_intent
        target_text_for_ml = canonical_text if canonical_text else clean_text
        predicted_intent, confidence = predict_intent(target_text_for_ml)
        if confidence >= 0.55 and predicted_intent != "UNKNOWN" and predicted_intent in INTENT_TO_COMMAND_MAP:
            mapped_info = INTENT_TO_COMMAND_MAP[predicted_intent].copy()
            mapped_info["phrase"] = target_text_for_ml
            mapped_info["original_phrase"] = clean_text
            mapped_info["ml_intent"] = predicted_intent
            mapped_info["ml_confidence"] = multilingual_conf if multilingual_conf is not None else confidence
            mapped_info["ml_used"] = True

            # If intent is GOTO_SLIDE / slide jump, extract the target page number
            if predicted_intent in ("GOTO_SLIDE", "GO_TO_PAGE") or mapped_info.get("command_type") == "go_to_page":
                p_match = _RE_PAGE_JUMP.search(target_text_for_ml) or _RE_PAGE_JUMP.search(clean_text)
                if not p_match:
                    p_match = _RE_PAGE_JUMP.search(_RE_FILLERS.sub(' ', target_text_for_ml))
                if p_match:
                    val = p_match.group(1).lower()
                    if val.isdigit():
                        mapped_info["page"] = int(val)
                    elif val in WORD_TO_NUM:
                        mapped_info["page"] = WORD_TO_NUM[val]

            dur = (time.perf_counter() - t0) * 1000.0
            log_voice_performance(clean_text, predicted_intent, mapped_info["ml_confidence"], False, dur, mapped_info.get("category", "General"), True)
            cmd_logger.debug(f"[ML Intent Match] '{clean_text}' (canonical: '{target_text_for_ml}') -> {predicted_intent} (conf: {confidence:.2f})")
            with _cache_lock:
                if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                    _COMMAND_CACHE[clean_text] = mapped_info
            return mapped_info
    except Exception as e:
        cmd_logger.debug(f"ML intent prediction bypassed: {e}")

    # If canonical_text was resolved via multilingual dictionary, check exact rule index for it as well
    if canonical_text and canonical_text in _EXACT_COMMAND_INDEX:
        info = _EXACT_COMMAND_INDEX[canonical_text].copy()
        info["phrase"] = canonical_text
        info["original_phrase"] = clean_text
        info["ml_used"] = False
        if multilingual_conf is not None:
            info["ml_confidence"] = multilingual_conf
        dur = (time.perf_counter() - t0) * 1000.0
        log_voice_performance(clean_text, "MULTILINGUAL_RULE", multilingual_conf or 1.0, True, dur, info.get("category", "General"), True)
        with _cache_lock:
            if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                _COMMAND_CACHE[clean_text] = info
        return info

    # Step 3: Filler-Stripped O(1) Hash Map Lookup
    stripped_text = _RE_FILLERS.sub(' ', clean_text)
    stripped_text = _RE_SPACES.sub(' ', stripped_text).strip()
    if stripped_text in _FILLER_STRIPPED_INDEX:
        info = _FILLER_STRIPPED_INDEX[stripped_text].copy()
        info["ml_used"] = False
        dur = (time.perf_counter() - t0) * 1000.0
        log_voice_performance(clean_text, "RULE_STRIPPED", 1.0, True, dur, info.get("category", "General"), True)
        with _cache_lock:
            if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                _COMMAND_CACHE[clean_text] = info
        return info
    if stripped_text in _EXACT_COMMAND_INDEX:
        info = _EXACT_COMMAND_INDEX[stripped_text].copy()
        info["ml_used"] = False
        dur = (time.perf_counter() - t0) * 1000.0
        log_voice_performance(clean_text, "RULE_STRIPPED", 1.0, True, dur, info.get("category", "General"), True)
        with _cache_lock:
            if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                _COMMAND_CACHE[clean_text] = info
        return info

    # Step 4: Dynamic Page / Slide Jump Patterns
    page_match = _RE_PAGE_JUMP.search(clean_text) or _RE_PAGE_JUMP.search(stripped_text)
    if page_match:
        val = page_match.group(1).lower()
        page_num = None
        if val.isdigit():
            page_num = int(val)
        elif val in WORD_TO_NUM:
            page_num = WORD_TO_NUM[val]

        if page_num is not None and page_num > 0:
            jump_info = {
                "key": "go_to_page",
                "category": "Presentation",
                "action": "slide_nav",
                "command_type": "go_to_page",
                "page": page_num,
                "phrase": f"go to page {page_num}",
                "ml_used": False
            }
            dur = (time.perf_counter() - t0) * 1000.0
            log_voice_performance(clean_text, "GOTO_SLIDE", 1.0, True, dur, "Presentation", True)
            return jump_info

    # Step 5: Substring Match Fallback (Whole-word boundary, longest phrase first)
    for phrase in _SORTED_COMMAND_PHRASES:
        pattern = r'\b' + re.escape(phrase) + r'\b'
        if re.search(pattern, clean_text) or (stripped_text and re.search(pattern, stripped_text)):
            info = _EXACT_COMMAND_INDEX[phrase]
            match_info = info.copy()
            match_info["phrase"] = phrase
            match_info["ml_used"] = False
            dur = (time.perf_counter() - t0) * 1000.0
            log_voice_performance(clean_text, "RULE_SUBSTRING", 1.0, True, dur, match_info.get("category", "General"), True)
            with _cache_lock:
                if len(_COMMAND_CACHE) < _CACHE_MAX_SIZE:
                    _COMMAND_CACHE[clean_text] = match_info
            return match_info

    dur = (time.perf_counter() - t0) * 1000.0
    log_voice_performance(clean_text, "UNKNOWN", 0.0, False, dur, "None", False)
    return None


def execute_command(user_id, parsed_info, client_context=None):
    """Command Execution Driver."""
    category = parsed_info["category"]
    phrase = parsed_info["phrase"]

    if category == "Presentation":
        cmd_type = parsed_info.get("command_type")
        ctrl_res = None
        # Avoid dual execution: If client_context is 'web', browser UI executes the transition directly
        if client_context != 'web':
            try:
                from backend.presentation_controller import get_presentation_controller
                ctrl = get_presentation_controller()
                if cmd_type == "next":
                    ctrl_res = ctrl.next_slide(source="voice")
                elif cmd_type == "prev":
                    ctrl_res = ctrl.previous_slide(source="voice")
                elif cmd_type == "first":
                    ctrl_res = ctrl.first_slide(source="voice")
                elif cmd_type == "last":
                    ctrl_res = ctrl.last_slide(source="voice")
                elif cmd_type == "fullscreen":
                    ctrl_res = ctrl.toggle_fullscreen(source="voice")
            except Exception as e:
                cmd_logger.warning(f"Presentation controller dispatch notice: {e}")

        res = {
            "success": True,
            "category": category,
            "command": phrase,
            "action": "slide_nav",
            "command_type": cmd_type,
            "page": parsed_info.get("page"),
            "message": f"Presentation slide action: '{phrase}'"
        }
        if ctrl_res:
            res["controller_result"] = ctrl_res
            if ctrl_res.get("ignored"):
                res["ignored"] = True
                res["executed"] = False
                res["reason"] = ctrl_res.get("reason", "cooldown_active")
            else:
                res["executed"] = True
        return res
    elif category == "Dashboard":
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": parsed_info["action"],
            "redirect_url": parsed_info.get("target"),
            "message": f"Executing Dashboard command: '{phrase}'"
        }
    elif category == "Theme":
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": "theme_change",
            "theme": parsed_info["theme"],
            "message": f"Switched theme to {parsed_info['theme']}."
        }
    elif category == "Compiler":
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": parsed_info.get("action", "compiler_cmd"),
            "command_type": parsed_info.get("command_type"),
            "target_lang": parsed_info.get("target_lang"),
            "redirect_url": parsed_info.get("target"),
            "message": f"Executing Compiler command: '{phrase}'"
        }
    elif category == "AI":
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": parsed_info.get("action", "ai_cmd"),
            "command_type": parsed_info.get("command_type"),
            "message": f"Executing AI Assistant command: '{phrase}'"
        }
    elif category == "Whiteboard":
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": parsed_info.get("action", "wb_cmd"),
            "command_type": parsed_info.get("command_type"),
            "color": parsed_info.get("color"),
            "redirect_url": parsed_info.get("target"),
            "message": f"Executing Whiteboard command: '{phrase}'"
        }
    elif category in ("System", "Session", "Global"):
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": parsed_info.get("action", "sys_cmd"),
            "command_type": parsed_info.get("command_type"),
            "redirect_url": parsed_info.get("target"),
            "message": f"Executing System command: '{phrase}'"
        }
    elif category == "Dictation":
        return {
            "success": True,
            "category": category,
            "command": phrase,
            "action": "dictation_cmd",
            "command_type": parsed_info.get("command_type"),
            "message": f"Dictation mode: '{parsed_info.get('command_type')}'"
        }
    
    return {
        "success": True,
        "category": category,
        "command": phrase,
        "action": parsed_info.get("action", "generic"),
        "message": f"Executed: '{phrase}'"
    }

def log_command(user_id, phrase, status="Executed", execution_time=0.0):
    """Log command to SQLite commands table, command_history table, and log file."""
    try:
        cmd_id = save_command_log(user_id, phrase, status=status, execution_time=execution_time)
        try:
            log_command_history(user_id, phrase, executed=(status == "Executed"))
        except Exception:
            pass
        return cmd_id
    except Exception as e:
        cmd_logger.error(f"Failed to log command '{phrase}' for user {user_id}: {e}")
        return None

def process_voice_command(user_id, raw_input_text, recognition_time_ms=0.0, audio_sample=None, threshold=None, client_context=None, request_id=None):
    """
    Central Process Voice Command Entry Point.
    Measures Recognition, Processing, Execution, and Total Time with high precision.
    Includes Two-Stage Voice Command Security (Speaker Verification -> ASR & Intent Execution).
    Includes Deduplication to ensure: One speech -> One recognition -> One execution.
    """
    t_start = time.perf_counter()

    # Idempotency check for unique request_id (Requirement 7)
    if request_id:
        with _REQUEST_ID_LOCK:
            if request_id in _PROCESSED_REQUEST_IDS:
                cached_res = _PROCESSED_REQUEST_IDS[request_id].copy()
                cached_res["duplicate"] = True
                cached_res["message"] = "Command already executed"
                cmd_logger.info(f"Duplicate request_id '{request_id}' skipped via idempotency cache.")
                return cached_res

    is_valid, err_msg = validate_command(raw_input_text)
    if not is_valid:
        cmd_logger.warning(f"Invalid Command Input from User {user_id}: {err_msg}")
        return {"success": False, "message": err_msg, "command": raw_input_text}

    # Debug Log Pipeline
    print(f"\nVoice Command Received: '{raw_input_text.strip()}'")
    username = str(user_id)
    try:
        from backend.database import get_user_by_id
        u = get_user_by_id(user_id)
        if u and u.get('username'):
            username = u['username']
    except Exception:
        pass
    print(f"Loading Session User: {username} (ID: {user_id})")

    # Stage 1: Speaker Verification (if command audio sample is provided)
    similarity_score = None
    check_thresh = threshold if threshold is not None else getattr(Config, 'VOICE_COMMAND_AUTH_THRESHOLD', getattr(Config, 'VOICE_MATCH_THRESHOLD', Config.VOICE_THRESHOLD))
    if audio_sample is not None:
        try:
            from backend.speech_auth import verify_speaker_audio
            is_matched, similarity_score, check_thresh = verify_speaker_audio(user_id, audio_sample, threshold=check_thresh)
            if not is_matched:
                print(f"Similarity = {similarity_score:.4f}")
                print(f"Below Threshold ({check_thresh:.4f})")
                print("Unauthorized Speaker")
                print("Command Rejected\n")
                log_command(user_id, raw_input_text.strip(), status="Ignored - Unauthorized Speaker", execution_time=0.0)
                cmd_logger.warning(
                    f"Ignored due to unauthorized speaker for User {user_id} | "
                    f"Similarity: {similarity_score:.4f} < Threshold: {check_thresh:.4f} | "
                    f"Command: '{raw_input_text.strip()}'"
                )
                return {
                    "success": False,
                    "ignored": True,
                    "unauthorized": True,
                    "authenticated": False,
                    "command": raw_input_text.strip(),
                    "similarity_score": similarity_score,
                    "threshold": check_thresh,
                    "message": "Unauthorized Speaker Detected. Voice authentication failed. Voice does not match authenticated user. Command Rejected."
                }
            print("Speaker Verified: True")
            print(f"Executing Command: {raw_input_text.strip()}\n")
            cmd_logger.info(f"Stage 1 Speaker Verification PASSED for User {user_id} (Score: {similarity_score:.4f} >= {check_thresh:.4f})")
        except Exception as ver_err:
            cmd_logger.warning(f"Speaker audio verification notice for User {user_id}: {ver_err}")
    else:
        print(f"Executing Command: '{raw_input_text.strip()}'\n")


    # Deduplication Guard: Group related navigation phrasings to prevent multi-advance ("next" vs "next slide")
    norm_text = raw_input_text.strip().lower()

    # Canonical intent bucketing for navigation commands (excluding editor line/word navigation and compiler errors)
    is_editor_or_diag = any(w in norm_text for w in ["line", "word", "character", "char", "error", "diagnostic", "issue", "tab"])

    is_next_nav = not is_editor_or_diag and (
        norm_text in ["next", "go next", "move next", "advance", "forward", "agli slide", "pudchi slide", "aage", "pudhe"] or
        (any(w in norm_text for w in ["next", "forward", "advance", "agli", "pudchi", "pudhe", "aage"]) and any(w in norm_text for w in ["slide", "page", "pan"]))
    )
    is_prev_nav = not is_editor_or_diag and (
        norm_text in ["previous", "prev", "go back", "back", "pichli slide", "maage", "pichhe"] or
        (any(w in norm_text for w in ["previous", "prev", "back", "pichli", "pichhe", "maage"]) and any(w in norm_text for w in ["slide", "page", "pan"]))
    )

    is_presentation_phrase = is_next_nav or is_prev_nav or any(w in norm_text for w in ["slide", "presentation"])
    active_dedup_window = 1.8 if is_presentation_phrase else DEDUP_WINDOW_SEC

    if is_next_nav:
        dedup_action = "NAV_NEXT_SLIDE"
    elif is_prev_nav:
        dedup_action = "NAV_PREV_SLIDE"
    else:
        dedup_action = norm_text

    norm_key = (user_id, dedup_action)

    now = time.time()
    with _dedup_lock:
        last_t = _last_execution_cache.get(norm_key, 0.0)
        if (now - last_t) < active_dedup_window:
            print(f"\nVoice detected:\n{raw_input_text.strip()}\n\nIntent:\n{dedup_action}\n\nIgnored duplicate command\n")
            cmd_logger.info(f"Duplicate command skipped within {active_dedup_window*1000:.0f}ms: '{raw_input_text}' (canonical: {dedup_action})")
            return {"success": True, "duplicate": True, "command": raw_input_text, "message": "Duplicate command ignored."}
        _last_execution_cache[norm_key] = now
        if is_presentation_phrase:
            print(f"\nVoice detected:\n{raw_input_text.strip()}\n\nIntent:\n{dedup_action}\n\nExecuting...\n\nCooldown Started ({active_dedup_window}s)\n")
        # Clean old entries
        if len(_last_execution_cache) > 200:
            _last_execution_cache.clear()

    # Step 1: Command Processing / Matching
    t_match_start = time.perf_counter()
    parsed_info = parse_command(raw_input_text)
    proc_time_ms = (time.perf_counter() - t_match_start) * 1000.0

    if not parsed_info:
        total_time_ms = (time.perf_counter() - t_start) * 1000.0 + recognition_time_ms
        log_command(user_id, raw_input_text.strip(), status="Unknown Command", execution_time=total_time_ms/1000.0)
        cmd_logger.info(
            f"Recognition : {recognition_time_ms:.1f} ms | "
            f"Processing : {proc_time_ms:.2f} ms | "
            f"Execution : 0.0 ms | "
            f"Total : {total_time_ms:.2f} ms | "
            f"Status : Unknown Command ('{raw_input_text.strip()}')"
        )
        return {
            "success": False,
            "unknown": True,
            "command": raw_input_text.strip(),
            "message": "Sorry, I couldn't understand that command. Please try again.",
            "timing": {
                "recognition_ms": round(recognition_time_ms, 2),
                "processing_ms": round(proc_time_ms, 2),
                "execution_ms": 0.0,
                "total_ms": round(total_time_ms, 2)
            }
        }

    # Step 2: Command Execution
    t_exec_start = time.perf_counter()
    exec_result = execute_command(user_id, parsed_info, client_context=client_context)
    exec_time_ms = (time.perf_counter() - t_exec_start) * 1000.0

    # Step 3: Total Timing & Logging
    total_time_ms = (time.perf_counter() - t_start) * 1000.0 + recognition_time_ms
    log_command(user_id, parsed_info["phrase"], status="Executed", execution_time=round(total_time_ms/1000.0, 4))

    cmd_logger.info(
        f"Recognition : {recognition_time_ms:.1f} ms | "
        f"Processing : {proc_time_ms:.2f} ms | "
        f"Execution : {exec_time_ms:.2f} ms | "
        f"Total : {total_time_ms:.2f} ms | "
        f"Command : '{parsed_info['phrase']}'"
    )

    exec_result["execution_time"] = round(total_time_ms / 1000.0, 4)
    exec_result["timing"] = {
        "recognition_ms": round(recognition_time_ms, 2),
        "processing_ms": round(proc_time_ms, 2),
        "execution_ms": round(exec_time_ms, 2),
        "total_ms": round(total_time_ms, 2)
    }
    exec_result["authenticated"] = True
    if similarity_score is not None:
        exec_result["similarity_score"] = similarity_score
        exec_result["threshold"] = check_thresh

    if request_id:
        with _REQUEST_ID_LOCK:
            if len(_PROCESSED_REQUEST_IDS) > 200:
                _PROCESSED_REQUEST_IDS.clear()
            _PROCESSED_REQUEST_IDS[request_id] = exec_result.copy()

    return exec_result


def process_audio_chunk(audio_bytes, is_final=False):
    """
    Process raw audio chunk (16kHz 16-bit mono PCM) via the single persistent KaldiRecognizer.
    Returns partial or final recognition text immediately with zero stream disruption.
    """
    rec = get_persistent_recognizer()
    if not rec or rec == "VOSK_TEXT_BRIDGE":
        return {"completed": False, "partial": "", "final": ""}

    with _recognizer_lock:
        try:
            t0 = time.perf_counter()
            if rec.AcceptWaveform(audio_bytes):
                res = json.loads(rec.Result())
                rec_text = res.get('text', '').strip()
                dur_ms = (time.perf_counter() - t0) * 1000.0
                try:
                    rec.Reset()
                except Exception:
                    pass
                return {"completed": True, "final": rec_text, "partial": "", "duration_ms": dur_ms}
            else:
                pres = json.loads(rec.PartialResult())
                p_text = pres.get('partial', '').strip()
                dur_ms = (time.perf_counter() - t0) * 1000.0
                if is_final:
                    fres = json.loads(rec.FinalResult())
                    rec_text = fres.get('text', '').strip()
                    try:
                        rec.Reset()
                    except Exception:
                        pass
                    return {"completed": True, "final": rec_text, "partial": p_text, "duration_ms": dur_ms}
                return {"completed": False, "final": "", "partial": p_text, "duration_ms": dur_ms}
        except Exception as e:
            cmd_logger.error(f"Error in KaldiRecognizer audio processing: {e}")
            try:
                rec.Reset()
            except Exception:
                pass
            return {"completed": False, "error": str(e)}

# Auto-start worker thread and warm up recognizer
start_command_worker()
