import os
import sys
import logging
from logging.handlers import RotatingFileHandler

# Prevent Werkzeug reloader crash on SpeechBrain optional LazyModules (e.g. k2_fsa, spacy)
try:
    from speechbrain.utils.importutils import LazyModule
    def _safe_getattr(self, attr):
        if attr in ('__file__', '__path__', '__loader__', '__spec__') and self.lazy_module is None:
            raise AttributeError(attr)
        try:
            mod = self.ensure_module(1)
            return getattr(mod, attr)
        except (ImportError, AttributeError, Exception) as e:
            raise AttributeError(str(e)) from e

    LazyModule.__getattr__ = _safe_getattr
except Exception:
    pass


# Load .env file automatically into os.environ if present
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), '.env')
    if os.path.exists(_env_path):
        load_dotenv(_env_path, override=True)
except ImportError:
    _env_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), '.env')
    if os.path.exists(_env_path):
        with open(_env_path, 'r', encoding='utf-8') as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith('#') and '=' in _line:
                    _k, _v = _line.split('=', 1)
                    os.environ[_k.strip()] = _v.strip()

class Config:
    """Base configuration class for Voice-Controlled Smart Classroom."""

    # Secret key for session management and security
    SECRET_KEY = os.environ.get('SECRET_KEY', 'smart_classroom_super_secret_key_2026')
    TEMPLATES_AUTO_RELOAD = True
    SEND_FILE_MAX_AGE_DEFAULT = 0

    # Base directory of the application
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))

    # SQLite Database Path
    DATABASE_PATH = os.path.join(BASE_DIR, 'database.db')

    # File upload directories
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    PDF_FOLDER = os.path.join(UPLOAD_FOLDER, 'pdf')
    PPT_FOLDER = os.path.join(UPLOAD_FOLDER, 'ppt')
    CONVERTED_FOLDER = os.path.join(UPLOAD_FOLDER, 'converted')

    VOICE_FOLDER = os.path.join(BASE_DIR, 'voice')
    EMBEDDING_FOLDER = os.path.join(BASE_DIR, 'voice_embeddings')
    STATIC_UPLOADS = os.path.join(BASE_DIR, 'static', 'uploads')
    PROFILE_UPLOADS = os.path.join(BASE_DIR, 'static', 'uploads', 'profile')
    STATIC_VOICE = os.path.join(BASE_DIR, 'static', 'voice')

    # Logging directories and files
    LOGS_DIR = os.path.join(BASE_DIR, 'logs')
    LOG_FILE = os.path.join(LOGS_DIR, 'application.log')
    VOICE_LOG_FILE = os.path.join(LOGS_DIR, 'voice.log')
    COMMAND_LOG_FILE = os.path.join(LOGS_DIR, 'commands.log')
    PRESENTATION_LOG_FILE = os.path.join(LOGS_DIR, 'presentation.log')
    COMPILER_LOG_FILE = os.path.join(LOGS_DIR, 'compiler.log')
    AI_LOG_FILE = os.path.join(LOGS_DIR, 'ai_debug.log')
    WHITEBOARD_LOG_FILE = os.path.join(LOGS_DIR, 'whiteboard.log')
    DASHBOARD_LOG_FILE = os.path.join(LOGS_DIR, 'dashboard.log')
    SESSION_LOG_FILE = os.path.join(LOGS_DIR, 'session.log')
    SYSTEM_LOG_FILE = os.path.join(LOGS_DIR, 'system.log')

    # Production hardening flags (Phase 10)
    LOG_LEVEL = "INFO"
    AUTO_CLEANUP = True

    # Upload constraints (Phase 5)
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024   # 50 MB maximum file upload size
    MAX_UPLOAD_SIZE = 50 * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg'}
    ALLOWED_AUDIO_EXTENSIONS = {'wav', 'webm', 'ogg', 'mp3'}
    ALLOWED_DOC_EXTENSIONS = {'pdf', 'ppt', 'pptx'}
    ALLOWED_EXTENSIONS = {'pdf', 'ppt', 'pptx'}

    # Voice Biometrics & Authentication Configuration (Enhanced & Configurable)
    VOICE_SAMPLE_RATE = 16000
    VOICE_DURATION = 5          # seconds
    VOICE_MATCH_THRESHOLD = float(os.environ.get('VOICE_MATCH_THRESHOLD', 0.60))  # Standardized match threshold for Voice Login Verification
    VOICE_BORDERLINE_MARGIN = float(os.environ.get('VOICE_BORDERLINE_MARGIN', 0.05))  # Margin below threshold to trigger single retry prompt
    VOICE_THRESHOLD = float(os.environ.get('VOICE_THRESHOLD', VOICE_MATCH_THRESHOLD))  # Standardized threshold for login verification
    VOICE_COMMAND_AUTH_THRESHOLD = float(os.environ.get('VOICE_COMMAND_AUTH_THRESHOLD', 0.45))  # Calibrated threshold for live commands: reliably passes genuine speech across pitch/tempo styles (0.77-0.99) while rejecting impostors (0.04-0.15)
    VOICE_COMMAND_THRESHOLD = float(os.environ.get('VOICE_COMMAND_THRESHOLD', 0.45))  # Standard command auth threshold
    DEFAULT_VOICE_AUTH_ENABLED = os.environ.get('DEFAULT_VOICE_AUTH_ENABLED', 'True').lower() in ('true', '1', 'yes')  # Strict biometric verification ON by default
    VOICE_TARGET_DURATION = 3.0 # seconds target duration for ECAPA-TDNN frame stabilization
    VOICE_SAMPLE_COUNT = 5      # 5 voice samples required for enrollment
    VOICE_N_MFCC = 13           # 13 MFCC coefficients (+ Delta + Delta-Delta -> 39 dims)
    VOICE_REVERIFY_INTERVAL = int(os.environ.get('VOICE_REVERIFY_INTERVAL', 3600)) # Session persistence duration (1 hour)

    # Vosk Offline Speech Recognition & Voice Commands Configuration (Phase 4)
    VOSK_MODEL_PATH = os.environ.get('VOSK_MODEL_PATH', os.path.join(BASE_DIR, 'models', 'vosk-model-small-en-us-0.15'))
    SAMPLE_RATE = 16000
    VOICE_TIMEOUT = 5
    MAX_COMMAND_LENGTH = 500

    # Session configuration
    SESSION_TIMEOUT = int(os.environ.get('SESSION_TIMEOUT', 3600))
    MAX_SESSION_HISTORY = 100
    MAX_BACKUPS = 20

    # Compiler API Configuration (Phase 5 Workspace - JDoodle & Judge0)
    SPEECHBRAIN_MODEL_PATH = os.environ.get('SPEECHBRAIN_MODEL_PATH', os.path.join(BASE_DIR, 'models', 'speechbrain'))
    JDOODLE_CLIENT_ID = os.environ.get('JDOODLE_CLIENT_ID', '')
    JDOODLE_CLIENT_SECRET = os.environ.get('JDOODLE_CLIENT_SECRET', '')
    JDOODLE_API_URL = os.environ.get('JDOODLE_API_URL', 'https://api.jdoodle.com/v1/execute')
    JUDGE0_API_URL = os.environ.get('JUDGE0_API_URL', 'https://judge0-ce.p.rapidapi.com')
    JUDGE0_API_KEY = os.environ.get('JUDGE0_API_KEY', '')
    MAX_CODE_SIZE = 50000
    MAX_INPUT_SIZE = 10000
    SUPPORTED_LANGUAGES = ['python', 'cpp', 'java']

    # Gemini AI Programming Assistant Configuration (Phase 6)
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    MAX_AI_REQUEST_SIZE = 50000
    AI_TIMEOUT = 30
    SUPPORTED_AI_LANGUAGES = ['python', 'cpp', 'java']

    # Interactive Smart Whiteboard Configuration (Phase 7)
    WHITEBOARD_FOLDER = os.path.join(UPLOAD_FOLDER, 'whiteboard')
    AUTO_SAVE_INTERVAL = 60
    SUPPORTED_EXPORTS = ['png', 'jpeg', 'svg', 'pdf', 'json']
    MAX_DRAWING_SIZE = 20 * 1024 * 1024

    # System Integration & Unified Dashboard Configuration (Phase 8)
    DASHBOARD_REFRESH_INTERVAL = 10
    ACTIVITY_HISTORY_LIMIT = 100
    NOTIFICATION_LIMIT = 50
    AUTO_SYNC_INTERVAL = 30

    # Session Management, Reports & Backup Configuration (Phase 9)
    REPORT_FOLDER = os.path.join(BASE_DIR, 'reports')
    BACKUP_FOLDER = os.path.join(BASE_DIR, 'backups')

    @classmethod
    def init_app(cls, app):
        """Ensure necessary directories exist on startup and configure application loggers."""
        os.makedirs(cls.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(cls.PDF_FOLDER, exist_ok=True)
        os.makedirs(cls.PPT_FOLDER, exist_ok=True)
        os.makedirs(cls.CONVERTED_FOLDER, exist_ok=True)
        os.makedirs(cls.WHITEBOARD_FOLDER, exist_ok=True)
        os.makedirs(cls.REPORT_FOLDER, exist_ok=True)
        os.makedirs(cls.BACKUP_FOLDER, exist_ok=True)
        os.makedirs(cls.VOICE_FOLDER, exist_ok=True)
        os.makedirs(cls.EMBEDDING_FOLDER, exist_ok=True)
        os.makedirs(cls.STATIC_UPLOADS, exist_ok=True)
        os.makedirs(cls.PROFILE_UPLOADS, exist_ok=True)
        os.makedirs(cls.STATIC_VOICE, exist_ok=True)
        os.makedirs(cls.LOGS_DIR, exist_ok=True)
        os.makedirs(os.path.join(cls.BASE_DIR, 'models'), exist_ok=True)

        if app is not None:
            cls.setup_logging(app)

    @classmethod
    def setup_logging(cls, app):
        """Configure rotating file loggers pointing to application.log, voice.log, commands.log, presentation.log, compiler.log, ai_debug.log, whiteboard.log, dashboard.log, session.log."""
        # Application log handler
        handler_exists = any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers)
        if not handler_exists:
            file_handler = RotatingFileHandler(cls.LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            formatter = logging.Formatter('[%(asctime)s] %(levelname)s in %(module)s: %(message)s')
            file_handler.setFormatter(formatter)
            file_handler.setLevel(logging.INFO)
            app.logger.addHandler(file_handler)
        
        app.logger.setLevel(logging.INFO)

        # Voice Log Handler
        voice_logger = logging.getLogger('voice_logger')
        if not voice_logger.handlers:
            vh = RotatingFileHandler(cls.VOICE_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            vh.setFormatter(logging.Formatter('[%(asctime)s] VOICE %(levelname)s: %(message)s'))
            vh.setLevel(logging.INFO)
            voice_logger.addHandler(vh)
            voice_logger.setLevel(logging.INFO)

        # Commands Log Handler
        commands_logger = logging.getLogger('commands_logger')
        if not commands_logger.handlers:
            ch = RotatingFileHandler(cls.COMMAND_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            ch.setFormatter(logging.Formatter('[%(asctime)s] COMMAND %(levelname)s: %(message)s'))
            ch.setLevel(logging.INFO)
            commands_logger.addHandler(ch)
            commands_logger.setLevel(logging.INFO)

        # Presentation Log Handler
        presentation_logger = logging.getLogger('presentation_logger')
        if not presentation_logger.handlers:
            ph = RotatingFileHandler(cls.PRESENTATION_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            ph.setFormatter(logging.Formatter('[%(asctime)s] PRESENTATION %(levelname)s: %(message)s'))
            ph.setLevel(logging.INFO)
            presentation_logger.addHandler(ph)
            presentation_logger.setLevel(logging.INFO)

        # Compiler Log Handler (Phase 5)
        compiler_logger = logging.getLogger('compiler_logger')
        if not compiler_logger.handlers:
            cplh = RotatingFileHandler(cls.COMPILER_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            cplh.setFormatter(logging.Formatter('[%(asctime)s] COMPILER %(levelname)s: %(message)s'))
            cplh.setLevel(logging.INFO)
            compiler_logger.addHandler(cplh)
            compiler_logger.setLevel(logging.INFO)

        # AI Debugger Log Handler (Phase 6)
        ai_logger = logging.getLogger('ai_logger')
        if not ai_logger.handlers:
            ailh = RotatingFileHandler(cls.AI_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            ailh.setFormatter(logging.Formatter('[%(asctime)s] AI %(levelname)s: %(message)s'))
            ailh.setLevel(logging.INFO)
            ai_logger.addHandler(ailh)
            ai_logger.setLevel(logging.INFO)

        # Whiteboard Log Handler (Phase 7)
        whiteboard_logger = logging.getLogger('whiteboard_logger')
        if not whiteboard_logger.handlers:
            wlh = RotatingFileHandler(cls.WHITEBOARD_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            wlh.setFormatter(logging.Formatter('[%(asctime)s] WHITEBOARD %(levelname)s: %(message)s'))
            wlh.setLevel(logging.INFO)
            whiteboard_logger.addHandler(wlh)
            whiteboard_logger.setLevel(logging.INFO)

        # Dashboard Log Handler (Phase 8)
        dashboard_logger = logging.getLogger('dashboard_logger')
        if not dashboard_logger.handlers:
            dlh = RotatingFileHandler(cls.DASHBOARD_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            dlh.setFormatter(logging.Formatter('[%(asctime)s] DASHBOARD %(levelname)s: %(message)s'))
            dlh.setLevel(logging.INFO)
            dashboard_logger.addHandler(dlh)
            dashboard_logger.setLevel(logging.INFO)

        # Session Log Handler (Phase 9)
        session_logger = logging.getLogger('session_logger')
        if not session_logger.handlers:
            slh = RotatingFileHandler(cls.SESSION_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            slh.setFormatter(logging.Formatter('[%(asctime)s] SESSION %(levelname)s: %(message)s'))
            slh.setLevel(logging.INFO)
            session_logger.addHandler(slh)
            session_logger.setLevel(logging.INFO)

        # System Log Handler (Phase 10)
        system_logger = logging.getLogger('system_logger')
        if not system_logger.handlers:
            sysh = RotatingFileHandler(cls.SYSTEM_LOG_FILE, maxBytes=2*1024*1024, backupCount=5, encoding='utf-8')
            sysh.setFormatter(logging.Formatter('[%(asctime)s] SYSTEM %(levelname)s: %(message)s'))
            sysh.setLevel(logging.INFO)
            system_logger.addHandler(sysh)
            system_logger.setLevel(logging.INFO)

        app.logger.info("Application, Voice, Commands, Presentation, Compiler, AI, Whiteboard, Dashboard, Session, and System loggers initialized successfully.")
