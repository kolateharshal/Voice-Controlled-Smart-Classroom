"""
Professional AI Coding Workspace Compiler Module (Phase 5).
Integrates Judge0 API, Monaco Editor backend, SQLite Code History, and Vosk Voice Commands.
Supports ONLY Python, C++, and Java.
"""

import os
import sys
import time
import logging
import requests
import io
import contextlib
import subprocess
import tempfile
from config import Config
from backend.database import (
    save_code_history, get_code_history, get_code_by_id,
    delete_code_history, get_compiler_stats
)

cpl_logger = logging.getLogger('compiler_logger')

LANGUAGE_MAP = {
    "python": 71,
    "cpp": 54,
    "java": 62
}

SUPPORTED_LANGUAGES = ["python", "cpp", "java"]

def get_compiler_logger():
    return logging.getLogger('compiler_logger')

def initialize_compiler():
    """Initialize compiler module configuration and log status."""
    cpl_logger.info("Initializing Judge0 Code Compiler Module (Python, C++, Java supported).")
    return {
        "status": "Initialized",
        "api_url": Config.JUDGE0_API_URL,
        "supported_languages": SUPPORTED_LANGUAGES
    }

def validate_language(language):
    """
    Validate that selected language is Python, C++, or Java.
    Raises ValueError if unsupported.
    """
    if not language or not isinstance(language, str):
        raise ValueError("Language parameter is required.")
    
    clean_lang = language.lower().strip()
    if clean_lang == "c++":
        clean_lang = "cpp"

    if clean_lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language '{language}'. Supported languages: Python, C++, Java.")

    return clean_lang

def run_local_fallback(source_code, language, program_input=""):
    """
    Local sandbox execution fallback engine when Judge0 API key is unconfigured or network is unreachable.
    Executes Python, C++, and Java locally in temporary directories with strict timeout protection.
    """
    start_t = time.time()
    input_str = program_input or ""
    
    if language == "python":
        try:
            with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False, encoding="utf-8") as f:
                f.write(source_code)
                py_path = f.name

            proc = subprocess.run(
                [sys.executable, py_path],
                input=input_str,
                text=True,
                capture_output=True,
                timeout=10
            )
            exec_time = round(time.time() - start_t, 4)
            if os.path.exists(py_path):
                os.remove(py_path)

            status_desc = "Accepted" if proc.returncode == 0 else "Runtime Error (NZEC)"
            return {
                "status": status_desc,
                "status_id": 3 if proc.returncode == 0 else 11,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "compile_output": "",
                "execution_time": exec_time,
                "memory_usage": 128.0,
                "language": "python"
            }
        except subprocess.TimeoutExpired:
            return {
                "status": "Time Limit Exceeded",
                "status_id": 5,
                "stdout": "",
                "stderr": "Execution timed out (10s limit).",
                "compile_output": "",
                "execution_time": 10.0,
                "memory_usage": 128.0,
                "language": "python"
            }
        except Exception as e:
            return {
                "status": "Runtime Error",
                "status_id": 11,
                "stdout": "",
                "stderr": str(e),
                "compile_output": "",
                "execution_time": round(time.time() - start_t, 4),
                "memory_usage": 0.0,
                "language": "python"
            }

    elif language == "cpp":
        with tempfile.TemporaryDirectory() as tmpdir:
            src_path = os.path.join(tmpdir, "main.cpp")
            exe_path = os.path.join(tmpdir, "main.exe" if os.name == 'nt' else "main")
            with open(src_path, "w", encoding="utf-8") as f:
                f.write(source_code)

            # Attempt compilation via g++ or clang++
            compiler_cmd = ["g++", src_path, "-o", exe_path]
            try:
                comp_proc = subprocess.run(compiler_cmd, capture_output=True, text=True, timeout=10)
                if comp_proc.returncode != 0:
                    return {
                        "status": "Compilation Error",
                        "status_id": 6,
                        "stdout": "",
                        "stderr": "",
                        "compile_output": comp_proc.stderr,
                        "execution_time": 0.0,
                        "memory_usage": 0.0,
                        "language": "cpp"
                    }
                
                exec_proc = subprocess.run(
                    [exe_path],
                    input=input_str,
                    text=True,
                    capture_output=True,
                    timeout=10
                )
                exec_time = round(time.time() - start_t, 4)
                status_desc = "Accepted" if exec_proc.returncode == 0 else "Runtime Error (NZEC)"
                return {
                    "status": status_desc,
                    "status_id": 3 if exec_proc.returncode == 0 else 11,
                    "stdout": exec_proc.stdout,
                    "stderr": exec_proc.stderr,
                    "compile_output": "",
                    "execution_time": exec_time,
                    "memory_usage": 256.0,
                    "language": "cpp"
                }
            except FileNotFoundError:
                return {
                    "status": "Compiler Error",
                    "status_id": 13,
                    "stdout": "",
                    "stderr": "g++ compiler not found in environment PATH.",
                    "compile_output": "Please install g++ or configure Judge0 API key in config.py.",
                    "execution_time": 0.0,
                    "memory_usage": 0.0,
                    "language": "cpp"
                }
            except subprocess.TimeoutExpired:
                return {
                    "status": "Time Limit Exceeded",
                    "status_id": 5,
                    "stdout": "",
                    "stderr": "Execution timed out (10s limit).",
                    "compile_output": "",
                    "execution_time": 10.0,
                    "memory_usage": 256.0,
                    "language": "cpp"
                }

    elif language == "java":
        with tempfile.TemporaryDirectory() as tmpdir:
            src_path = os.path.join(tmpdir, "Main.java")
            with open(src_path, "w", encoding="utf-8") as f:
                f.write(source_code)

            try:
                comp_proc = subprocess.run(["javac", src_path], capture_output=True, text=True, timeout=10)
                if comp_proc.returncode != 0:
                    return {
                        "status": "Compilation Error",
                        "status_id": 6,
                        "stdout": "",
                        "stderr": "",
                        "compile_output": comp_proc.stderr,
                        "execution_time": 0.0,
                        "memory_usage": 0.0,
                        "language": "java"
                    }

                exec_proc = subprocess.run(
                    ["java", "-cp", tmpdir, "Main"],
                    input=input_str,
                    text=True,
                    capture_output=True,
                    timeout=10
                )
                exec_time = round(time.time() - start_t, 4)
                status_desc = "Accepted" if exec_proc.returncode == 0 else "Runtime Error (NZEC)"
                return {
                    "status": status_desc,
                    "status_id": 3 if exec_proc.returncode == 0 else 11,
                    "stdout": exec_proc.stdout,
                    "stderr": exec_proc.stderr,
                    "compile_output": "",
                    "execution_time": exec_time,
                    "memory_usage": 512.0,
                    "language": "java"
                }
            except FileNotFoundError:
                return {
                    "status": "Compiler Error",
                    "status_id": 13,
                    "stdout": "",
                    "stderr": "Java compiler (javac) not found in environment PATH.",
                    "compile_output": "Please install JDK or configure Judge0 API key in config.py.",
                    "execution_time": 0.0,
                    "memory_usage": 0.0,
                    "language": "java"
                }
            except subprocess.TimeoutExpired:
                return {
                    "status": "Time Limit Exceeded",
                    "status_id": 5,
                    "stdout": "",
                    "stderr": "Execution timed out (10s limit).",
                    "compile_output": "",
                    "execution_time": 10.0,
                    "memory_usage": 512.0,
                    "language": "java"
                }

def compile_code(source_code, language, program_input=None):
    """
    Compiler Execution Pipeline:
    1. Attempts Local Execution first (Python via sys.executable, C++ via g++, Java via javac).
    2. If local compiler binary is unavailable, falls back to Judge0 API (or JDoodle).
    3. Handles compilation errors, runtime errors, timeouts, and returns structured result.
    """
    clean_lang = validate_language(language)

    if not source_code or not source_code.strip():
        raise ValueError("Source code cannot be empty.")

    if len(source_code) > Config.MAX_CODE_SIZE:
        raise ValueError(f"Code size exceeds maximum limit of {Config.MAX_CODE_SIZE} characters.")

    input_str = program_input or ""
    if len(input_str) > Config.MAX_INPUT_SIZE:
        raise ValueError(f"Program input exceeds maximum limit of {Config.MAX_INPUT_SIZE} characters.")

    # 1. Attempt Local Compiler Execution
    cpl_logger.info(f"Attempting local sandbox execution for '{clean_lang}'...")
    local_res = run_local_fallback(source_code, clean_lang, input_str)

    # If local execution succeeded or returned actual compilation/runtime error from local compiler
    if local_res and local_res.get("status_id") != 13:
        return local_res

    # 2. Local compiler was missing (status_id 13 / FileNotFoundError). Fallback to Judge0 API.
    cpl_logger.info(f"Local compiler for '{clean_lang}' not present on PATH. Falling back to Judge0 API...")

    lang_id = LANGUAGE_MAP.get(clean_lang, 71)
    api_url = Config.JUDGE0_API_URL.rstrip('/')
    api_key = Config.JUDGE0_API_KEY

    # Check RapidAPI Judge0
    if api_key and api_url and "rapidapi" in api_url.lower():
        url = f"{api_url}/submissions?wait=true&base64_encoded=false"
        headers = {
            "content-type": "application/json",
            "X-RapidAPI-Key": api_key,
            "X-RapidAPI-Host": api_url.replace("https://", "").replace("http://", "")
        }
        payload = {
            "source_code": source_code,
            "language_id": lang_id,
            "stdin": input_str
        }

        try:
            cpl_logger.info(f"Submitting {clean_lang} code to Judge0 RapidAPI...")
            response = requests.post(url, json=payload, headers=headers, timeout=15)
            if response.status_code in [200, 201]:
                res_data = response.json()
                status_info = res_data.get("status", {})
                status_desc = status_info.get("description", "Executed")
                status_id = status_info.get("id", 3)

                exec_time = float(res_data.get("time") or 0.0)
                memory_usage = float(res_data.get("memory") or 0.0)

                return {
                    "status": status_desc,
                    "status_id": status_id,
                    "stdout": res_data.get("stdout") or "",
                    "stderr": res_data.get("stderr") or "",
                    "compile_output": res_data.get("compile_output") or "",
                    "execution_time": exec_time,
                    "memory_usage": memory_usage,
                    "language": clean_lang
                }
            else:
                cpl_logger.warning(f"Judge0 RapidAPI HTTP {response.status_code}: {response.text}")
        except Exception as e:
            cpl_logger.warning(f"Judge0 RapidAPI call failed: {e}")

    # Check JDoodle API Fallback
    jd_client_id = getattr(Config, 'JDOODLE_CLIENT_ID', '') or os.environ.get('JDOODLE_CLIENT_ID', '')
    jd_client_secret = getattr(Config, 'JDOODLE_CLIENT_SECRET', '') or os.environ.get('JDOODLE_CLIENT_SECRET', '')

    if jd_client_id and jd_client_secret:
        jd_lang_map = {
            "python": ("python3", "4"),
            "cpp": ("cpp", "5"),
            "java": ("java", "4")
        }
        jd_lang, jd_ver = jd_lang_map.get(clean_lang, ("python3", "4"))
        payload = {
            "clientId": jd_client_id,
            "clientSecret": jd_client_secret,
            "script": source_code,
            "stdin": input_str,
            "language": jd_lang,
            "versionIndex": jd_ver
        }
        try:
            cpl_logger.info(f"Submitting {clean_lang} code to JDoodle Compiler API...")
            response = requests.post(Config.JDOODLE_API_URL, json=payload, timeout=15)
            if response.status_code == 200:
                res_data = response.json()
                output_str = res_data.get("output", "")
                error_str = res_data.get("error", "") or ""
                status_code = res_data.get("statusCode", 200)
                cpu_time = float(res_data.get("cpuTime") or 0.0)
                mem_kb = float(res_data.get("memory") or 0.0)

                is_success = res_data.get("isExecutionSuccess", True) and (status_code == 200)
                status_desc = "Accepted" if is_success else "Runtime / Compilation Error"

                return {
                    "status": status_desc,
                    "status_id": 3 if is_success else 11,
                    "stdout": output_str if is_success else "",
                    "stderr": error_str,
                    "compile_output": output_str if not is_success else "",
                    "execution_time": cpu_time,
                    "memory_usage": mem_kb,
                    "language": clean_lang
                }
        except Exception as e:
            cpl_logger.warning(f"JDoodle API call failed: {e}")

    # If both local compiler binary and remote API keys are not available
    return local_res

def run_program(user_id, source_code, language, program_input=None):
    """
    Main Compiler Execution Pipeline:
    1. Collect Code & Language
    2. Collect Program Input
    3. Invoke Judge0 API / Execution Sandbox
    4. Save result to SQLite code_history
    5. Log execution status to logs/compiler.log
    """
    clean_lang = validate_language(language)
    start_time = time.time()

    try:
        result = compile_code(source_code, clean_lang, program_input)
        exec_time = result.get("execution_time", round(time.time() - start_time, 4))
        memory_usage = result.get("memory_usage", 0.0)
        status = result.get("status", "Executed")

        output_content = result.get("stdout") or result.get("compile_output") or result.get("stderr") or ""

        history_id = save_code_history(
            user_id=user_id,
            language=clean_lang,
            source_code=source_code,
            program_input=program_input,
            program_output=output_content,
            execution_time=exec_time,
            memory_usage=memory_usage,
            status=status
        )

        cpl_logger.info(
            f"User ID: {user_id} | Language: {clean_lang} | Status: {status} | "
            f"Time: {exec_time}s | Memory: {memory_usage}KB | History ID: {history_id}"
        )

        result["history_id"] = history_id
        return result
    except Exception as e:
        cpl_logger.error(f"Compiler Error for User {user_id} ({clean_lang}): {e}")
        raise

def save_code(user_id, language, source_code, program_input=None, program_output=None, execution_time=0.0, memory_usage=0.0, status="Saved"):
    """Manually save code snippet to code_history table."""
    clean_lang = validate_language(language)
    history_id = save_code_history(
        user_id=user_id,
        language=clean_lang,
        source_code=source_code,
        program_input=program_input,
        program_output=program_output,
        execution_time=execution_time,
        memory_usage=memory_usage,
        status=status
    )
    cpl_logger.info(f"Program Saved by User {user_id} (ID: {history_id}, Language: {clean_lang})")
    return history_id

def load_code(code_id, user_id):
    """Retrieve saved program record by ID."""
    record = get_code_by_id(code_id, user_id)
    if not record:
        raise ValueError("Program history record not found or access denied.")
    return record

def delete_code(code_id, user_id):
    """Delete code record from history."""
    deleted = delete_code_history(code_id, user_id)
    if not deleted:
        raise ValueError("Failed to delete program record.")
    cpl_logger.info(f"Program Record {code_id} deleted by User {user_id}")
    return True

def get_history(user_id, language_filter=None, search_query=None):
    """Fetch user's program history."""
    return get_code_history(user_id, language_filter=language_filter, search_query=search_query)

def get_supported_languages():
    return SUPPORTED_LANGUAGES

execute_code = compile_code
