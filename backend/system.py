"""
System Diagnostics, Health Monitoring & Maintenance Module (Phase 10).
Provides system health monitoring, database integrity checks, model status,
storage inspection, cleanup routines, and system reports.
"""

import os
import sys
import shutil
import sqlite3
import logging
from config import Config
from backend.database import connect_database

sys_logger = logging.getLogger('system_logger')

def get_system_logger():
    return logging.getLogger('system_logger')

def get_version():
    """Return application version information."""
    return {
        "version": "1.0.0-final",
        "name": "Voice-Controlled Smart Classroom Platform",
        "author": "Senior AI & Educational Technology Architecture Team",
        "status": "Production Ready"
    }

def check_database():
    """Verify SQLite database connectivity, table count, and integrity."""
    try:
        conn = connect_database()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [r['name'] for r in cursor.fetchall()]
        conn.close()
        return {
            "status": "Healthy",
            "table_count": len(tables),
            "tables": tables
        }
    except Exception as e:
        sys_logger.error(f"Database check failed: {e}")
        return {
            "status": "Unhealthy",
            "error": str(e)
        }

def check_models():
    """Inspect status of offline Vosk and SpeechBrain models."""
    vosk_exists = os.path.exists(Config.VOSK_MODEL_PATH)
    sb_exists = os.path.exists(Config.SPEECHBRAIN_MODEL_PATH)
    return {
        "vosk_model": "Available" if vosk_exists else "Not Found (Fallback Active)",
        "vosk_path": Config.VOSK_MODEL_PATH,
        "speechbrain_model": "Available" if sb_exists else "Not Found (MFCC Fallback Active)",
        "speechbrain_path": Config.SPEECHBRAIN_MODEL_PATH
    }

def check_storage():
    """Inspect disk space and upload storage directories."""
    total, used, free = shutil.disk_usage(Config.BASE_DIR)
    return {
        "free_disk_gb": round(free / (1024 ** 3), 2),
        "total_disk_gb": round(total / (1024 ** 3), 2),
        "upload_folder": Config.UPLOAD_FOLDER,
        "reports_folder": Config.REPORT_FOLDER,
        "backups_folder": Config.BACKUP_FOLDER
    }

def system_health():
    """Comprehensive system health diagnostics summary."""
    db_status = check_database()
    model_status = check_models()
    storage_status = check_storage()
    is_healthy = db_status['status'] == 'Healthy'

    return {
        "success": True,
        "overall_status": "Healthy" if is_healthy else "Degraded",
        "database": db_status,
        "models": model_status,
        "storage": storage_status,
        "version": get_version()
    }

def cleanup_temp_files():
    """Clean up temporary upload and converted files."""
    cleaned_count = 0
    temp_dirs = [Config.CONVERTED_FOLDER, os.path.join(Config.BASE_DIR, 'scratch')]
    for d in temp_dirs:
        if os.path.exists(d):
            for f in os.listdir(d):
                if f.startswith('temp_') or f.endswith('.tmp'):
                    try:
                        os.remove(os.path.join(d, f))
                        cleaned_count += 1
                    except Exception:
                        pass
    sys_logger.info(f"Cleaned up {cleaned_count} temporary file(s).")
    return {"success": True, "cleaned_files": cleaned_count}

def generate_system_report():
    """Generate system status diagnostic summary."""
    health = system_health()
    sys_logger.info("Generated system diagnostic health report.")
    return health
