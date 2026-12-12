import os
import time
import wave
import re
import traceback
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, jsonify, send_file, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from backend.database import (
    create_user, get_user_by_username, get_user_by_email, get_user_by_id,
    update_profile, change_password, update_last_login, delete_user,
    username_exists, email_exists, save_voice_embedding, load_voice_embedding,
    delete_voice_profile, get_command_history, clear_command_history
)
from backend.session import start_user_session, end_user_session
from backend.utils import validate_password_complexity, save_profile_picture, login_required
from backend.speech_auth import enroll_voice, verify_speaker, retrain_voice, get_voice_logger, cache_speaker_embedding, get_cached_speaker_embedding, load_embedding
from backend.speech_command import (
    start_listener, stop_listener, get_listener_status,
    process_voice_command, get_commands_logger
)
from backend.presentation import (
    upload_pdf, upload_ppt, open_presentation, delete_presentation,
    download_presentation, list_presentations, favorite_presentation,
    replace_presentation, get_presentation_logger
)
from backend.compiler import (
    run_program, save_code, load_code, delete_code, get_history, get_compiler_logger
)
from backend.ai_debug import (
    debug_code, explain_code, optimize_code, analyze_complexity,
    chat_with_ai, load_history as load_ai_history_func,
    clear_history as clear_ai_history_func, get_ai_logger
)
from backend.dashboard import (
    load_dashboard, load_statistics, load_recent_files, search_everything,
    get_notifications, create_notification, update_activity, load_current_session,
    sync_modules, get_dashboard_logger
)
from backend.session import (
    start_session, save_session, restore_session, end_session,
    generate_report, create_backup, restore_backup, delete_backup,
    load_statistics as load_session_stats_func, check_unrecovered_session,
    get_session_logger
)
from backend.system import (
    system_health, check_database, check_models, check_storage,
    generate_system_report, get_version, cleanup_temp_files, get_system_logger
)
from backend.database import (
    get_compiler_stats, delete_ai_history_entry, mark_notifications_read,
    get_activity_feed, get_session_history_db, get_user_reports_db, get_user_backups_db,
    save_whiteboard_drawing, get_user_drawings, get_drawing_by_id, delete_drawing_record, get_whiteboard_stats
)
from config import Config

auth_bp = Blueprint('auth', __name__)
voice_logger = get_voice_logger()
cmd_logger = get_commands_logger()
pres_logger = get_presentation_logger()
cpl_logger = get_compiler_logger()
ai_logger = get_ai_logger()
dash_logger = get_dashboard_logger()
sess_logger = get_session_logger()
sys_logger = get_system_logger()

def verify_password(stored_password_hash, provided_password):
    return check_password_hash(stored_password_hash, provided_password)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.is_json
        or request.form.get('is_ajax') == 'true'
    )

    # Redirect already authenticated users ONLY on GET requests
    if request.method == 'GET' and 'user_id' in session and session.get('authenticated'):
        return redirect(url_for('dashboard'))

    # If submitting registration while an old session exists, clear the old session cleanly
    if request.method == 'POST' and 'user_id' in session:
        session.clear()

    if request.method == 'POST':
        full_name = request.form.get('name', '').strip()
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if not all([full_name, username, email, password, confirm_password]):
            msg = 'All required fields must be filled.'
            if is_ajax:
                return jsonify({'success': False, 'message': msg}), 400
            flash(msg, 'danger')
            return render_template('register.html')

        if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', email):
            msg = 'Please enter a valid email address.'
            if is_ajax:
                return jsonify({'success': False, 'message': msg}), 400
            flash(msg, 'danger')
            return render_template('register.html')

        if username_exists(username):
            msg = f"Username '{username}' is already taken. Please choose another username."
            if is_ajax:
                return jsonify({'success': False, 'message': msg}), 400
            flash(msg, 'warning')
            return render_template('register.html')

        if email_exists(email):
            msg = f"Email address '{email}' is already registered. Please log in or use another email."
            if is_ajax:
                return jsonify({'success': False, 'message': msg}), 400
            flash(msg, 'warning')
            return render_template('register.html')

        if password != confirm_password:
            msg = 'Passwords do not match.'
            if is_ajax:
                return jsonify({'success': False, 'message': msg}), 400
            flash(msg, 'danger')
            return render_template('register.html')

        is_valid_pw, pw_error = validate_password_complexity(password)
        if not is_valid_pw:
            if is_ajax:
                return jsonify({'success': False, 'message': pw_error}), 400
            flash(pw_error, 'danger')
            return render_template('register.html')

        profile_pic_filename = 'default-profile.png'
        file = request.files.get('profile_picture')
        if file and file.filename != '':
            try:
                profile_pic_filename = save_profile_picture(file)
            except Exception as e:
                msg = f'Image upload error: {e}'
                if is_ajax:
                    return jsonify({'success': False, 'message': msg}), 400
                flash(msg, 'danger')
                return render_template('register.html')

        hashed_password = generate_password_hash(password, method='scrypt')

        try:
            user_id = create_user(
                full_name=full_name,
                username=username,
                email=email,
                password_hash=hashed_password,
                profile_picture=profile_pic_filename
            )
            current_app.logger.info(f"User Registration Successful: Username '{username}', User ID: {user_id}")

            # Check for 5 voice sample recordings provided during registration
            voice_samples = [request.files.get(f'sample_{i}') for i in range(1, Config.VOICE_SAMPLE_COUNT + 1) if request.files.get(f'sample_{i}')]
            if not voice_samples:
                voice_samples = [f for f in request.files.getlist('samples') if f and f.filename != '']

            if voice_samples:
                user_voice_dir = os.path.join(Config.VOICE_FOLDER, f"user_{user_id}")
                os.makedirs(user_voice_dir, exist_ok=True)
                saved_paths = []
                for idx, sample_file in enumerate(voice_samples, 1):
                    if sample_file and sample_file.filename != '':
                        s_path = os.path.join(user_voice_dir, f"sample_{idx}.wav")
                        sample_file.save(s_path)
                        saved_paths.append(s_path)
                
                if saved_paths:
                    try:
                        enroll_voice(user_id, saved_paths)
                        current_app.logger.info(f"{len(saved_paths)}-Sample Voice Profile Enrolled for User ID {user_id} during registration.")
                    except Exception as ve:
                        current_app.logger.error(f"Voice enrollment error during registration for User ID {user_id}: {ve}\n{traceback.format_exc()}")
                    finally:
                        # Clean up raw temporary recordings after feature extraction
                        for sp in saved_paths:
                            if os.path.exists(sp):
                                try:
                                    os.remove(sp)
                                except Exception:
                                    pass

            if is_ajax:
                return jsonify({
                    'success': True,
                    'message': 'Registration & 5-Sample Voice Profile completed! You may now log in.',
                    'redirect_url': url_for('auth.login')
                })

            flash('Registration successful! You may now log in.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            current_app.logger.error(f"Registration error for '{username}': {e}\n{traceback.format_exc()}")
            if is_ajax:
                return jsonify({'success': False, 'message': f'Registration error: {e}'}), 400
            flash(f'Registration error: {e}', 'danger')
            return render_template('register.html')

    return render_template('register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # If active session exists, bypass login and redirect to dashboard
    if 'user_id' in session and session.get('authenticated'):
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        remember = request.form.get('remember') == 'on'

        if not username or not password:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
                return jsonify({'success': False, 'message': 'Username and password required.'}), 400
            flash('Please enter both username and password.', 'danger')
            return render_template('login.html')

        user = get_user_by_username(username)

        if not user or not verify_password(user['password_hash'], password):
            current_app.logger.warning(f"Failed Login Attempt for '{username}'.")
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
                return jsonify({'success': False, 'message': 'Invalid username or password.'}), 401
            flash('Invalid username or password.', 'danger')
            return render_template('login.html')

        update_last_login(user['id'])

        v_data = load_voice_embedding(user['id'])
        voice_enrolled = bool(v_data and v_data.get('voice_status') == 'Enrolled' and os.path.exists(v_data.get('voice_embedding_path') or ''))

        # Establish authenticated session (PART 10)
        session.clear()
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['name'] = user['full_name']
        session['email'] = user['email']
        session['authenticated'] = True
        session['voice_authenticated'] = False
        session['voice_verified'] = False
        session['voice_status'] = 'Enrolled' if voice_enrolled else 'Not Enrolled'
        session['login_time'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        session['login_timestamp'] = time.time()
        session['session_timestamp'] = time.time()
        session['voice_auth_timestamp'] = time.time()
        session['voice_auth_enabled'] = True if voice_enrolled else getattr(Config, 'DEFAULT_VOICE_AUTH_ENABLED', True)
        session['voice_borderline_retry'] = 0
        session['active_speaker_id'] = user['id']
        session.permanent = remember

        # Cache active user embedding vector in RAM for fast command authorization
        if voice_enrolled:
            user_emb = load_embedding(user['id'])
            if user_emb is not None:
                cache_speaker_embedding(user['id'], user_emb)

        active_session_id = start_user_session(user['id'])
        session['session_id'] = active_session_id

        current_app.logger.info(f"User Login Successful: '{username}' (Voice Enrolled: {voice_enrolled}) -> Direct to Dashboard")

        # Directly enter the dashboard with username and password only
        target_url = url_for('dashboard')

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
            return jsonify({
                'success': True,
                'voice_required': False,
                'redirect_url': target_url
            })

        return redirect(target_url)

    return render_template('login.html')

# --- Phase 3: Voice Biometrics Routes ---

@auth_bp.route('/voice/verify', methods=['POST'])
def voice_verify():
    user_id = session.get('pending_voice_user_id') or session.get('user_id')
    if not user_id:
        return jsonify({'success': False, 'message': 'Session expired. Please log in again.', 'redirect_url': url_for('auth.login')}), 401

    user = get_user_by_id(user_id)
    if not user:
        return jsonify({'success': False, 'message': 'User not found.', 'redirect_url': url_for('auth.login')}), 404

    retry_count = session.get('voice_retry_count', 0) + 1
    session['voice_retry_count'] = retry_count

    file = request.files.get('audio_file') or request.files.get('audio')
    if not file or file.filename == '':
        return jsonify({'success': False, 'message': 'No voice audio sample received.'}), 400

    temp_dir = os.path.join(Config.VOICE_FOLDER, f"temp_{user_id}")
    os.makedirs(temp_dir, exist_ok=True)
    temp_audio_path = os.path.join(temp_dir, f"verify_{int(time.time())}.wav")
    file.save(temp_audio_path)

    try:
        result = verify_speaker(user_id, temp_audio_path, threshold=Config.VOICE_THRESHOLD)
    finally:
        if os.path.exists(temp_audio_path):
            try:
                os.remove(temp_audio_path)
            except Exception:
                pass

    if result.get('authenticated'):
        remember = session.get('remember_me', False)
        session.clear()
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['name'] = user['full_name']
        session['email'] = user['email']
        session['login_time'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        session['login_timestamp'] = time.time()
        session['voice_auth_timestamp'] = time.time()
        session['voice_verified'] = True
        session['voice_auth_enabled'] = True
        session['voice_borderline_retry'] = 0
        session['active_speaker_id'] = user['id']
        session.permanent = remember


        # Cache active user embedding vector in RAM for fast command authorization
        user_emb = load_embedding(user['id'])
        if user_emb is not None:
            cache_speaker_embedding(user['id'], user_emb)

        active_session_id = start_user_session(user['id'])
        session['session_id'] = active_session_id

        voice_logger.info(f"Voice Verification PASSED & Active Speaker Profile Cached for '{user['username']}' (Score: {result.get('similarity_score')})")
        return jsonify({
            'success': True,
            'message': 'Voice Verified! Access Granted.',
            'similarity_score': result.get('similarity_score'),
            'redirect_url': url_for('dashboard')
        })
    else:
        if retry_count >= 2:
            voice_logger.warning(f"Voice Verification FAILED 2 times for user '{user['username']}'. Lockout triggered.")
            session.clear()
            return jsonify({
                'success': False,
                'max_retries': True,
                'message': 'Voice Not Matched. Maximum 2 attempts exceeded. Returning to Login.',
                'redirect_url': url_for('auth.login')
            }), 401
        else:
            remaining = 2 - retry_count
            voice_logger.info(f"Voice Verification attempt {retry_count}/2 failed for user '{user['username']}'.")
            return jsonify({
                'success': False,
                'retry_count': retry_count,
                'remaining_attempts': remaining,
                'similarity_score': result.get('similarity_score'),
                'message': f"Voice Not Matched. Attempt {retry_count} of 2. ({remaining} attempt remaining)."
            }), 401

@auth_bp.route('/voice/enroll', methods=['POST'])
@login_required
def voice_enroll():
    user_id = session.get('user_id')
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 404

    files = request.files.getlist('samples') or [request.files.get(f'sample_{i}') for i in range(1, 6) if request.files.get(f'sample_{i}')]
    files = [f for f in files if f and f.filename != '']

    if not files:
        return jsonify({'success': False, 'message': 'Please provide voice sample recordings for enrollment.'}), 400

    user_voice_dir = os.path.join(Config.VOICE_FOLDER, f"user_{user_id}")
    os.makedirs(user_voice_dir, exist_ok=True)
    saved_sample_paths = []

    try:
        for idx, file in enumerate(files, 1):
            sample_path = os.path.join(user_voice_dir, f"sample_{idx}.wav")
            file.save(sample_path)
            saved_sample_paths.append(sample_path)

        res = enroll_voice(user_id, saved_sample_paths)
        session['voice_verified'] = True
        return jsonify({
            'success': True,
            'message': f'Voice Profile Created Successfully with {res.get("sample_count")} recordings!',
            'voice_status': 'Enrolled'
        })
    except Exception as e:
        voice_logger.error(f"Error during voice enrollment for user {user_id}: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'{e}'}), 500
    finally:
        for sp in saved_sample_paths:
            if os.path.exists(sp):
                try:
                    os.remove(sp)
                except Exception:
                    pass

@auth_bp.route('/voice/retrain', methods=['POST'])
@login_required
def voice_retrain_route():
    return voice_enroll()

@auth_bp.route('/voice/delete', methods=['POST'])
@login_required
def voice_delete_route():
    user_id = session.get('user_id')
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 404

    try:
        emb_file = os.path.join(Config.EMBEDDING_FOLDER, f"user_{user_id}.npy")
        if os.path.exists(emb_file):
            os.remove(emb_file)

        delete_voice_profile(user_id)
        voice_logger.info(f"Voice Profile deleted for User ID: {user_id}")
        return jsonify({'success': True, 'message': 'Voice profile deleted successfully.'})
    except Exception as e:
        voice_logger.error(f"Error deleting voice profile for User ID {user_id}: {e}")
        return jsonify({'success': False, 'message': f'Error deleting voice profile: {e}'}), 500

# --- Phase 4: Vosk Offline Voice Command System Routes ---

@auth_bp.route('/voice/start', methods=['POST'])
@login_required
def voice_start_route():
    res = start_listener()
    return jsonify({'success': True, 'status': res['status'], 'active': res['active']})

@auth_bp.route('/voice/stop', methods=['POST'])
@login_required
def voice_stop_route():
    res = stop_listener()
    return jsonify({'success': True, 'status': res['status'], 'active': res['active']})

@auth_bp.route('/voice/status', methods=['GET'])
@login_required
def voice_status_route():
    res = get_listener_status()
    return jsonify({'success': True, 'status': res['status'], 'active': res['active']})

@auth_bp.route('/voice/history', methods=['GET'])
@login_required
def voice_history_route():
    user_id = session.get('user_id')
    history = get_command_history(user_id, limit=30)
    return jsonify({'success': True, 'history': history})

@auth_bp.route('/voice/clear_history', methods=['POST'])
@login_required
def voice_clear_history_route():
    user_id = session.get('user_id')
    count = clear_command_history(user_id)
    return jsonify({'success': True, 'message': f'Cleared {count} command history records.'})

@auth_bp.route('/voice/toggle_auth_mode', methods=['GET', 'POST'])
@login_required
def toggle_voice_auth_mode():
    """
    Toggle or retrieve Voice Authentication Mode (MODE 1: OFF vs MODE 2: ON).
    Persists toggle state in Flask session across requests.
    """
    user_id = session.get('user_id')
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        if 'enabled' in data:
            new_state = bool(data['enabled'])
        else:
            new_state = not session.get('voice_auth_enabled', False)

        session['voice_auth_enabled'] = new_state
        session['voice_borderline_retry'] = 0
        session.modified = True

        state_str = "ON" if new_state else "OFF"
        voice_logger.info(f"User {user_id}: Voice Authentication Mode set to {state_str}")
        print(f"\n[VOICE AUTH] Voice Authentication Mode: {state_str} for User {user_id}\n")

        return jsonify({
            'success': True,
            'voice_auth_enabled': new_state,
            'state': state_str,
            'message': f"Voice Authentication {'Enabled' if new_state else 'Disabled'}"
        })
    else:
        enabled = session.get('voice_auth_enabled', False)
        return jsonify({
            'success': True,
            'voice_auth_enabled': enabled,
            'state': "ON" if enabled else "OFF"
        })

@auth_bp.route('/voice/process_command', methods=['POST'])
@login_required
def voice_process_command_route():
    t_route_start = time.perf_counter()
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({
            'success': False,
            'unauthorized': True,
            'redirect': url_for('auth.login'),
            'message': 'Please log in again.'
        }), 401

    user = get_user_by_id(user_id)
    if not user:
        return jsonify({
            'success': False,
            'unauthorized': True,
            'redirect': url_for('auth.login'),
            'message': 'User profile not found. Please log in again.'
        }), 401

    voice_auth_enabled = session.get('voice_auth_enabled', False)

    # Extract command text and audio sample
    if request.is_json:
        req_data = request.get_json() or {}
        command_text = req_data.get('command') or req_data.get('text', '')
        request_id = req_data.get('request_id')
        skip_execution = req_data.get('skip_execution') in (True, 'true')
    else:
        command_text = request.form.get('command') or request.form.get('text', '')
        request_id = request.form.get('request_id')
        skip_execution = request.form.get('skip_execution') in (True, 'true')

    audio_file = request.files.get('audio_file') or request.files.get('audio') or request.files.get('file')
    has_audio = audio_file and audio_file.filename != ''

    # =========================================================================
    # MODE 1: Voice Authentication OFF (Open Assistant Mode)
    # =========================================================================
    if not voice_auth_enabled:
        voice_logger.info("Voice Authentication: OFF | Skipping Speaker Verification | Running Vosk | Executing Command")
        print("\nVoice Authentication: OFF")
        print("Skipping Speaker Verification")
        print("Running Vosk")
        print(f"Executing Command: '{command_text.strip()}'\n")

        # If frontend already executed the command locally, skip backend re-execution and only log
        if skip_execution and command_text.strip():
            from backend.speech_command import log_command
            log_command(user_id, command_text.strip(), status="Executed")
            return jsonify({
                'success': True,
                'logged': True,
                'command': command_text.strip(),
                'authenticated': True,
                'voice_auth_enabled': False
            }), 200

        temp_audio_path = None
        try:
            # If command_text is empty but audio is uploaded, transcribe with Vosk
            if not command_text and has_audio:
                temp_dir = os.path.join(Config.VOICE_FOLDER, f"temp_{user_id}")
                os.makedirs(temp_dir, exist_ok=True)
                temp_audio_path = os.path.join(temp_dir, f"cmd_{int(time.time() * 1000)}.wav")
                audio_file.save(temp_audio_path)
                from backend.speech_auth import ensure_wav_16k_mono_pcm16
                ensure_wav_16k_mono_pcm16(temp_audio_path)
                from backend.speech_command import process_audio_chunk
                import wave
                try:
                    with wave.open(temp_audio_path, 'rb') as wf:
                        raw_pcm = wf.readframes(wf.getnframes())
                except Exception:
                    with open(temp_audio_path, 'rb') as f:
                        f.seek(44)
                        raw_pcm = f.read()
                rec_res = process_audio_chunk(raw_pcm, is_final=True)
                command_text = rec_res.get('final', '').strip() or rec_res.get('partial', '').strip()

            if not command_text:
                return jsonify({'success': False, 'message': 'No command detected.'}), 400

            result = process_voice_command(user_id, command_text, audio_sample=None, threshold=None, client_context='web', request_id=request_id)
            result['authenticated'] = True
            result['voice_auth_enabled'] = False
            route_ms = (time.perf_counter() - t_route_start) * 1000.0
            voice_logger.info(f"[VOICE-PERF] Action=ROUTE_COMMAND | Mode=OPEN_ASSISTANT | Command='{command_text}' | Latency={route_ms:.1f}ms")
            return jsonify(result), 200 if result.get('success') else 400
        finally:
            if temp_audio_path and os.path.exists(temp_audio_path):
                try:
                    os.remove(temp_audio_path)
                except Exception:
                    pass

    # =========================================================================
    # MODE 2: Voice Authentication ON (Strict Biometric Verification Gate)
    # =========================================================================
    voice_logger.info("Voice Authentication: ON | Speaker Verification Required")
    print("\nVoice Authentication: ON")

    if not has_audio:
        voice_logger.warning(f"User {user_id}: Voice Authentication ON but no audio provided.")
        return jsonify({
            'success': False,
            'unauthorized': True,
            'authenticated': False,
            'voice_auth_enabled': True,
            'message': 'Audio sample required for voice authentication.'
        }), 401

    temp_audio_path = None
    try:
        temp_dir = os.path.join(Config.VOICE_FOLDER, f"temp_{user_id}")
        os.makedirs(temp_dir, exist_ok=True)
        temp_audio_path = os.path.join(temp_dir, f"cmd_{int(time.time() * 1000)}.wav")
        audio_file.save(temp_audio_path)

        audio_size = os.path.getsize(temp_audio_path)
        from backend.speech_auth import ensure_wav_16k_mono_pcm16, read_wav_file, validate_audio_quality
        try:
            ensure_wav_16k_mono_pcm16(temp_audio_path)
            audio_data, audio_sr = read_wav_file(temp_audio_path)
        except ValueError as qual_val_err:
            voice_logger.warning(f"User {user_id}: Audio read/duration notice: {qual_val_err} (size={audio_size} bytes)")
            return jsonify({
                'success': False,
                'unauthorized': True,
                'retry': True,
                'authenticated': False,
                'voice_auth_enabled': True,
                'message': str(qual_val_err)
            }), 401
        audio_duration = float(len(audio_data)) / float(audio_sr) if audio_sr and len(audio_data) > 0 else 0.0

        is_qual_valid, qual_err = validate_audio_quality(audio_data, sr=audio_sr, min_duration=0.35, is_enrollment=False)
        if not is_qual_valid:
            voice_logger.warning(f"User {user_id}: Audio quality validation notice: {qual_err} (size={audio_size} bytes, duration={audio_duration:.2f}s)")
            return jsonify({
                'success': False,
                'unauthorized': True,
                'retry': True,
                'authenticated': False,
                'voice_auth_enabled': True,
                'message': qual_err
            }), 401

        # Transcribe with Vosk if text wasn't provided
        if not command_text:
            try:
                from backend.speech_command import process_audio_chunk
                import wave
                try:
                    with wave.open(temp_audio_path, 'rb') as wf:
                        raw_pcm = wf.readframes(wf.getnframes())
                except Exception:
                    with open(temp_audio_path, 'rb') as f:
                        f.seek(44)
                        raw_pcm = f.read()
                rec_res = process_audio_chunk(raw_pcm, is_final=True)
                command_text = rec_res.get('final', '').strip() or rec_res.get('partial', '').strip()
            except Exception as asr_err:
                voice_logger.warning(f"Vosk offline transcription fallback notice: {asr_err}")

        if not command_text:
            return jsonify({'success': False, 'message': 'No command detected in audio recording.'}), 400

        print("Recording Voice")
        print("Audio Loaded")
        print("Generating Embedding")
        print("Loading Stored Embedding")

        # Use calibrated threshold for live command verification (ring buffer audio is shorter/noisier)
        match_threshold = getattr(Config, 'VOICE_COMMAND_AUTH_THRESHOLD', 0.45)
        borderline_margin = getattr(Config, 'VOICE_BORDERLINE_MARGIN', 0.07)

        # Diagnostic logging (Requirement 11)
        ts_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        v_data = get_user_by_id(user_id)
        u_name = v_data.get('username', f'user_{user_id}') if v_data else f'user_{user_id}'
        v_status = v_data.get('voice_status', 'Unknown') if v_data else 'Unknown'

        voice_logger.info(
            f"[{ts_now}] [AUTH-DIAGNOSTIC] Selected User: {user_id} ({u_name}) | Voice Status: {v_status} | "
            f"Authentication Attempt Started: True | Audio Duration: {audio_duration:.2f}s | Audio Size: {audio_size} bytes | Command: '{command_text.strip()}'"
        )

        try:
            from backend.speech_auth import verify_speaker_audio
            is_matched, similarity_score, threshold_val = verify_speaker_audio(user_id, temp_audio_path, threshold=match_threshold)
        except Exception as ver_err:
            voice_logger.error(f"[{ts_now}] [AUTH-DIAGNOSTIC] Verification service error for User {user_id}: {ver_err}\n{traceback.format_exc()}")
            # Fail closed on service/model error (Requirement 6)
            return jsonify({
                'success': False,
                'unauthorized': True,
                'authenticated': False,
                'voice_auth_enabled': True,
                'message': 'Voice authentication service error. Protected command rejected.'
            }), 401

        retry_count = session.get('voice_borderline_retry', 0)

        # Borderline match & Retry Mechanism (ask once: "Please repeat your command.")
        if not is_matched and (threshold_val - borderline_margin) <= similarity_score < threshold_val and retry_count == 0:
            session['voice_borderline_retry'] = 1
            session.modified = True
            voice_logger.info(
                f"[{ts_now}] [AUTH-DIAGNOSTIC] Borderline match for User {user_id}: "
                f"Similarity: {similarity_score:.4f}, Threshold: {threshold_val:.4f}. Requesting repeat."
            )
            print(f"Similarity Score: {similarity_score:.4f}")
            print(f"Threshold: {threshold_val:.4f}")
            print("Borderline Match -> Requesting Retry: Please repeat your command.\n")
            return jsonify({
                'success': False,
                'retry': True,
                'borderline': True,
                'similarity_score': similarity_score,
                'threshold': threshold_val,
                'message': 'Please repeat your command.'
            }), 200

        session['voice_borderline_retry'] = 0
        session.modified = True

        if not is_matched:
            print(f"Similarity: {similarity_score:.4f}")
            print(f"Threshold: {threshold_val:.4f}")
            print("Unauthorized Speaker")
            print("Command Cancelled\n")
            voice_logger.warning(
                f"[{ts_now}] [AUTH-DIAGNOSTIC] Verification REJECTED | User: {user_id} ({u_name}) | "
                f"Similarity Score: {similarity_score:.4f} < Threshold: {threshold_val:.4f} | "
                f"Authentication Decision: REJECTED | Command Execution Allowed: NO | Command: '{command_text.strip()}'"
            )
            return jsonify({
                'success': False,
                'unauthorized': True,
                'authenticated': False,
                'similarity_score': similarity_score,
                'threshold': threshold_val,
                'message': 'Unauthorized Speaker Detected. Voice does not match authenticated user. Command Rejected.'
            }), 401

        # Speaker Verified
        print(f"Similarity Score: {similarity_score:.4f}")
        print(f"Threshold: {threshold_val:.4f}")
        print("Speaker Verified")
        print("Running Vosk")
        print("Command Classified")
        print(f"Executing Command: '{command_text.strip()}'\n")

        voice_logger.info(
            f"[{ts_now}] [AUTH-DIAGNOSTIC] Verification ACCEPTED | User: {user_id} ({u_name}) | "
            f"Similarity Score: {similarity_score:.4f} >= Threshold: {threshold_val:.4f} | "
            f"Authentication Decision: ACCEPTED | Command Execution Allowed: YES | Command: '{command_text.strip()}'"
        )

        session['voice_verified'] = True
        session['voice_auth_timestamp'] = time.time()
        session.modified = True

        result = process_voice_command(user_id, command_text, audio_sample=None, threshold=None, client_context='web', request_id=request_id)
        result['authenticated'] = True
        result['similarity_score'] = similarity_score
        result['threshold'] = threshold_val
        result['voice_auth_enabled'] = True
        route_ms = (time.perf_counter() - t_route_start) * 1000.0
        voice_logger.info(f"[VOICE-PERF] Action=ROUTE_COMMAND | Mode=STRICT_AUTH | Command='{command_text}' | Score={similarity_score:.4f} | Latency={route_ms:.1f}ms")
        return jsonify(result), 200
    finally:
        if temp_audio_path and os.path.exists(temp_audio_path):
            try:
                os.remove(temp_audio_path)
            except Exception:
                pass


# --- Phase 5: Presentation Management & PDF.js Routes ---

@auth_bp.route('/presentation/upload', methods=['POST'])
@login_required
def presentation_upload():
    user_id = session.get('user_id')
    file = request.files.get('file') or request.files.get('presentation')
    if not file or file.filename == '':
        return jsonify({'success': False, 'message': 'No presentation file selected.'}), 400

    ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
    try:
        if ext == 'pdf':
            record = upload_pdf(user_id, file)
        elif ext in ['ppt', 'pptx']:
            record = upload_ppt(user_id, file)
        else:
            return jsonify({'success': False, 'message': 'Allowed extensions: PDF, PPT, PPTX'}), 400

        pdf_url = url_for('auth.serve_presentation_file', filename=os.path.basename(record['converted_pdf']))
        
        # Return JSON if requested via AJAX/fetch
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json or 'json' in request.headers.get('Accept', ''):
            return jsonify({
                'success': True,
                'message': f"Presentation '{record['title']}' uploaded successfully!",
                'presentation': record,
                'pdf_url': pdf_url
            })

        flash(f"Presentation '{record['title']}' uploaded successfully!", 'success')
        return redirect(url_for('dashboard'))
    except Exception as e:
        pres_logger.error(f"Error during presentation upload for user {user_id}: {e}")
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json or 'json' in request.headers.get('Accept', ''):
            return jsonify({'success': False, 'message': f"Upload failed: {e}"}), 500
        flash(f"Upload failed: {e}", 'danger')
        return redirect(url_for('dashboard'))

@auth_bp.route('/presentation/<int:presentation_id>', methods=['GET'])
@auth_bp.route('/presentation/view/<int:presentation_id>', methods=['GET'])
@auth_bp.route('/presentation/open/<int:presentation_id>', methods=['GET'])
@login_required
def presentation_open(presentation_id):
    """
    Unified route to open a presentation.
    - If requested via /presentation/open/<id> or AJAX/fetch/JSON: returns JSON payload for inline PDF.js rendering.
    - If requested via standard browser URL navigation (/presentation/<id>): loads the dashboard with presentation active.
    """
    user_id = session.get('user_id')
    try:
        record = open_presentation(user_id, presentation_id)
        pdf_filename = os.path.basename(record['converted_pdf'])
        pdf_url = url_for('auth.serve_presentation_file', filename=pdf_filename)

        is_ajax = (
            '/open/' in request.path or
            request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
            request.is_json or
            'application/json' in request.headers.get('Accept', '') or
            request.args.get('format') == 'json'
        )

        if is_ajax:
            return jsonify({
                'success': True,
                'presentation': record,
                'pdf_url': pdf_url
            })

        user = get_user_by_id(user_id)
        return render_template(
            'dashboard.html',
            user=user,
            active_presentation_id=presentation_id,
            active_presentation=record,
            active_pdf_url=pdf_url
        )
    except Exception as e:
        pres_logger.warning(f"Failed opening presentation {presentation_id} for user {user_id}: {e}")
        is_ajax = (
            '/open/' in request.path or
            request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
            request.is_json or
            'application/json' in request.headers.get('Accept', '') or
            request.args.get('format') == 'json'
        )
        if is_ajax:
            return jsonify({'success': False, 'message': 'Presentation not found.'}), 404
        flash('Presentation not found.', 'warning')
        return redirect(url_for('dashboard'))

@auth_bp.route('/presentation/delete/<int:presentation_id>', methods=['POST', 'GET'])
@login_required
def presentation_delete(presentation_id):
    user_id = session.get('user_id')
    try:
        delete_presentation(user_id, presentation_id)
        is_ajax = (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
            request.is_json or
            'application/json' in request.headers.get('Accept', '')
        )
        if is_ajax:
            return jsonify({'success': True, 'message': 'Presentation deleted successfully.'})
        flash('Presentation deleted successfully.', 'success')
        return redirect(url_for('dashboard'))
    except Exception as e:
        pres_logger.error(f"Error deleting presentation {presentation_id}: {e}")
        is_ajax = (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
            request.is_json or
            'application/json' in request.headers.get('Accept', '')
        )
        if is_ajax:
            return jsonify({'success': False, 'message': str(e)}), 500
        flash(f"Delete failed: {e}", 'danger')
        return redirect(url_for('dashboard'))

@auth_bp.route('/presentation/download/<int:presentation_id>', methods=['GET'])
@login_required
def presentation_download(presentation_id):
    user_id = session.get('user_id')
    try:
        file_path, filename = download_presentation(user_id, presentation_id)
        return send_file(file_path, as_attachment=True, download_name=filename)
    except Exception as e:
        flash(f"Download failed: {e}", "danger")
        return redirect(url_for('dashboard'))

@auth_bp.route('/presentations', methods=['GET'])
@auth_bp.route('/presentation/list', methods=['GET'])
@login_required
def presentation_list():
    user_id = session.get('user_id')
    presentations = list_presentations(user_id, limit=20)
    for p in presentations:
        p['pdf_url'] = url_for('auth.serve_presentation_file', filename=os.path.basename(p['converted_pdf']))
    return jsonify({'success': True, 'presentations': presentations})

@auth_bp.route('/presentation/favorite/<int:presentation_id>', methods=['POST'])
@login_required
def presentation_favorite(presentation_id):
    user_id = session.get('user_id')
    try:
        favorite_presentation(user_id, presentation_id)
        return jsonify({'success': True, 'message': 'Favorite status updated.'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@auth_bp.route('/presentation/replace/<int:presentation_id>', methods=['POST'])
@login_required
def presentation_replace(presentation_id):
    user_id = session.get('user_id')
    file = request.files.get('file') or request.files.get('presentation')
    if not file or file.filename == '':
        return jsonify({'success': False, 'message': 'No replacement file provided.'}), 400

    try:
        new_record = replace_presentation(user_id, presentation_id, file)
        pdf_url = url_for('auth.serve_presentation_file', filename=os.path.basename(new_record['converted_pdf']))
        
        is_ajax = (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
            request.is_json or
            'application/json' in request.headers.get('Accept', '')
        )
        if is_ajax:
            return jsonify({
                'success': True,
                'message': 'Presentation replaced successfully!',
                'presentation': new_record,
                'pdf_url': pdf_url
            })
        flash('Presentation replaced successfully!', 'success')
        return redirect(url_for('auth.presentation_open', presentation_id=presentation_id))
    except Exception as e:
        pres_logger.error(f"Error replacing presentation {presentation_id}: {e}")
        is_ajax = (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
            request.is_json or
            'application/json' in request.headers.get('Accept', '')
        )
        if is_ajax:
            return jsonify({'success': False, 'message': str(e)}), 500
        flash(f"Replace failed: {e}", 'danger')
        return redirect(url_for('dashboard'))

@auth_bp.route('/presentation/file/<path:filename>', methods=['GET'])
@login_required
def serve_presentation_file(filename):
    """Serve PDF & Converted presentation files safely to PDF.js viewer."""
    possible_dirs = [
        Config.CONVERTED_FOLDER,
        Config.PDF_FOLDER,
        Config.PPT_FOLDER,
        Config.UPLOAD_FOLDER,
        os.path.join(Config.UPLOAD_FOLDER, 'presentations')
    ]
    # Clean and search in possible directories
    clean_name = os.path.basename(filename)
    for d in possible_dirs:
        full_path = os.path.join(d, clean_name)
        if os.path.exists(full_path):
            return send_from_directory(d, clean_name)
        # Also check with subpath if provided
        sub_path = os.path.join(d, filename)
        if os.path.exists(sub_path):
            return send_from_directory(d, filename)

    return jsonify({'error': 'File not found'}), 404

@auth_bp.route('/logout')
def logout():
    user_id = session.get('user_id')
    username = session.get('username')
    session_id = session.get('session_id')
    login_time = session.get('login_timestamp')

    if session_id:
        end_user_session(session_id, login_time)

    session.clear()
    if username:
        current_app.logger.info(f"User Logout: '{username}' (User ID: {user_id})")

    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/change-password', methods=['POST'])
@login_required
def change_password_route():
    user_id = session.get('user_id')
    user = get_user_by_id(user_id)

    current_password = request.form.get('current_password', '').strip()
    new_password = request.form.get('new_password', '').strip()
    confirm_password = request.form.get('confirm_password', '').strip()

    if not all([current_password, new_password, confirm_password]):
        flash('All password fields are required.', 'danger')
        return redirect(url_for('profile'))

    if not verify_password(user['password_hash'], current_password):
        flash('Incorrect current password.', 'danger')
        return redirect(url_for('profile'))

    if new_password != confirm_password:
        flash('New passwords do not match.', 'danger')
        return redirect(url_for('profile'))

    is_valid, err_msg = validate_password_complexity(new_password)
    if not is_valid:
        flash(err_msg, 'danger')
        return redirect(url_for('profile'))

    new_hashed_password = generate_password_hash(new_password, method='scrypt')
    change_password(user_id, new_hashed_password)
    flash('Password updated successfully!', 'success')
    return redirect(url_for('profile'))

@auth_bp.route('/edit-profile', methods=['POST'])
@login_required
def edit_profile():
    user_id = session.get('user_id')
    user = get_user_by_id(user_id)

    full_name = request.form.get('name', '').strip()
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip()

    if not all([full_name, username, email]):
        flash('Full Name, Username, and Email cannot be empty.', 'danger')
        return redirect(url_for('profile'))

    if username_exists(username, exclude_user_id=user_id):
        flash('Username is already taken.', 'warning')
        return redirect(url_for('profile'))

    if email_exists(email, exclude_user_id=user_id):
        flash('Email address is already registered.', 'warning')
        return redirect(url_for('profile'))

    profile_pic = user.get('profile_picture', 'default-profile.png')
    file = request.files.get('profile_picture')
    if file and file.filename != '':
        try:
            profile_pic = save_profile_picture(file)
        except Exception as e:
            flash(f'Image upload error: {e}', 'danger')
            return redirect(url_for('profile'))

    update_profile(user_id=user_id, full_name=full_name, username=username, email=email, profile_picture=profile_pic)
    session['name'] = full_name
    session['username'] = username
    session['email'] = email
    flash('Profile updated successfully!', 'success')
    return redirect(url_for('profile'))

@auth_bp.route('/delete-account', methods=['POST'])
@login_required
def delete_account():
    user_id = session.get('user_id')
    confirm_text = request.form.get('confirm_delete', '').strip()
    if confirm_text != 'DELETE':
        flash('Account deletion cancelled. Type DELETE to confirm.', 'warning')
        return redirect(url_for('profile'))

    delete_user(user_id)
    session.clear()
    flash('Your account and associated data have been permanently deleted.', 'info')
    return redirect(url_for('auth.login'))

# --- Phase 5: AI Coding Workspace Compiler Routes ---

@auth_bp.route('/compiler')
@login_required
def compiler_page():
    """Redirect legacy compiler route to unified dashboard compiler section."""
    return redirect('/dashboard#compiler-section')

@auth_bp.route('/compiler/run', methods=['POST'])
@login_required
def compiler_run():
    """Execute code via Judge0 / Sandbox pipeline and return execution result."""
    user_id = session.get('user_id')
    req_data = request.get_json() or {}

    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')
    program_input = req_data.get('program_input', '')

    if not source_code or not source_code.strip():
        return jsonify({'success': False, 'message': 'Source code cannot be empty.'}), 400

    try:
        result = run_program(
            user_id=user_id,
            source_code=source_code,
            language=language,
            program_input=program_input
        )
        return jsonify({'success': True, 'result': result})
    except ValueError as ve:
        return jsonify({'success': False, 'message': str(ve)}), 400
    except Exception as e:
        cpl_logger.error(f"Compiler API Execution Error: {e}")
        return jsonify({'success': False, 'message': f"Compilation failure: {e}"}), 500

@auth_bp.route('/compiler/save', methods=['POST'])
@login_required
def compiler_save():
    """Manually save program entry to SQLite code_history."""
    user_id = session.get('user_id')
    req_data = request.get_json() or {}

    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')
    program_input = req_data.get('program_input', '')
    program_output = req_data.get('program_output', '')
    exec_time = req_data.get('execution_time', 0.0)
    memory_usage = req_data.get('memory_usage', 0.0)
    status = req_data.get('status', 'Saved')

    if not source_code or not source_code.strip():
        return jsonify({'success': False, 'message': 'Source code cannot be empty.'}), 400

    try:
        history_id = save_code(
            user_id=user_id,
            language=language,
            source_code=source_code,
            program_input=program_input,
            program_output=program_output,
            execution_time=exec_time,
            memory_usage=memory_usage,
            status=status
        )
        return jsonify({'success': True, 'message': 'Program saved to Code History successfully!', 'history_id': history_id})
    except Exception as e:
        return jsonify({'success': False, 'message': f"Failed to save program: {e}"}), 500

@auth_bp.route('/compiler/history', methods=['GET'])
@login_required
def compiler_history():
    """Retrieve user's program code history with search/filtering."""
    user_id = session.get('user_id')
    lang_filter = request.args.get('lang', None)
    query = request.args.get('q', None)

    history = get_history(user_id, language_filter=lang_filter, search_query=query)
    return jsonify({'success': True, 'history': history})

@auth_bp.route('/compiler/load/<int:code_id>', methods=['GET'])
@login_required
def compiler_load(code_id):
    """Retrieve specific saved program record from SQLite history."""
    user_id = session.get('user_id')
    try:
        record = load_code(code_id, user_id)
        return jsonify({'success': True, 'program': record})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 404

@auth_bp.route('/compiler/delete/<int:code_id>', methods=['POST'])
@login_required
def compiler_delete(code_id):
    """Delete specific code entry from SQLite history."""
    user_id = session.get('user_id')
    try:
        delete_code(code_id, user_id)
        return jsonify({'success': True, 'message': 'Program history entry deleted successfully.'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@auth_bp.route('/compiler/stats', methods=['GET'])
@login_required
def compiler_stats():
    """Retrieve workspace compiler performance statistics."""
    user_id = session.get('user_id')
    stats = get_compiler_stats(user_id)
    return jsonify({'success': True, 'stats': stats})

# --- Phase 6: Gemini AI Programming Assistant Routes ---

@auth_bp.route('/ai/debug', methods=['POST'])
def ai_debug_route():
    """AI Debug Code endpoint."""
    user_id = session.get('user_id') or 1
    req_data = request.get_json(silent=True) or {}

    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')
    compiler_error = req_data.get('compiler_error', '')

    ai_logger.info("Received request")
    ai_logger.info(f"Language: {language}")
    ai_logger.info(f"Compiler error: {compiler_error if compiler_error else 'None'}")

    if not source_code or not source_code.strip():
        ai_logger.warning("Empty source code submitted for AI debugging")
        return jsonify({'success': False, 'message': 'Source code cannot be empty.'}), 400

    try:
        res = debug_code(user_id=user_id, source_code=source_code, language=language, compiler_error=compiler_error)
        ai_logger.info(f"Sending response | Corrected code length: {len(res.get('corrected_code', ''))}")
        return jsonify(res)
    except ValueError as ve:
        ai_logger.warning(f"AI Debug validation error: {ve}")
        return jsonify({'success': False, 'message': str(ve)}), 400
    except Exception as e:
        ai_logger.error(f"AI Debug Exception:\n{traceback.format_exc()}")
        print(f"AI Debug Full Stack Trace:\n{traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'AI Debugger error: {e}'}), 500

@auth_bp.route('/ai/explain', methods=['POST'])
@login_required
def ai_explain_route():
    """AI Explain Code endpoint."""
    user_id = session.get('user_id')
    req_data = request.get_json() or {}

    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')

    if not source_code or not source_code.strip():
        return jsonify({'success': False, 'message': 'Source code cannot be empty.'}), 400

    try:
        res = explain_code(user_id=user_id, source_code=source_code, language=language)
        return jsonify(res)
    except ValueError as ve:
        return jsonify({'success': False, 'message': str(ve)}), 400
    except Exception as e:
        ai_logger.error(f"AI Explain Error: {e}")
        return jsonify({'success': False, 'message': f"AI Explain error: {e}"}), 500

@auth_bp.route('/ai/optimize', methods=['POST'])
@login_required
def ai_optimize_route():
    """AI Optimize Code endpoint."""
    user_id = session.get('user_id')
    req_data = request.get_json() or {}

    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')

    if not source_code or not source_code.strip():
        return jsonify({'success': False, 'message': 'Source code cannot be empty.'}), 400

    try:
        res = optimize_code(user_id=user_id, source_code=source_code, language=language)
        return jsonify(res)
    except ValueError as ve:
        return jsonify({'success': False, 'message': str(ve)}), 400
    except Exception as e:
        ai_logger.error(f"AI Optimize Error: {e}")
        return jsonify({'success': False, 'message': f"AI Optimizer error: {e}"}), 500

@auth_bp.route('/ai/complexity', methods=['POST'])
@login_required
def ai_complexity_route():
    """AI Complexity Analysis endpoint."""
    user_id = session.get('user_id')
    req_data = request.get_json() or {}

    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')

    if not source_code or not source_code.strip():
        return jsonify({'success': False, 'message': 'Source code cannot be empty.'}), 400

    try:
        res = analyze_complexity(user_id=user_id, source_code=source_code, language=language)
        return jsonify(res)
    except ValueError as ve:
        return jsonify({'success': False, 'message': str(ve)}), 400
    except Exception as e:
        ai_logger.error(f"AI Complexity Error: {e}")
        return jsonify({'success': False, 'message': f"AI Complexity analysis error: {e}"}), 500

@auth_bp.route('/ai/chat', methods=['POST'])
@login_required
def ai_chat_route():
    """AI Chat Assistant endpoint."""
    user_id = session.get('user_id')
    req_data = request.get_json() or {}

    user_message = req_data.get('message', '')
    source_code = req_data.get('source_code', '')
    language = req_data.get('language', 'python')

    if not user_message or not user_message.strip():
        return jsonify({'success': False, 'message': 'Chat message cannot be empty.'}), 400

    try:
        res = chat_with_ai(user_id=user_id, user_message=user_message, source_code=source_code, language=language)
        return jsonify(res)
    except ValueError as ve:
        return jsonify({'success': False, 'message': str(ve)}), 400
    except Exception as e:
        ai_logger.error(f"AI Chat Error: {e}")
        return jsonify({'success': False, 'message': f"AI Chat error: {e}"}), 500

@auth_bp.route('/ai/history', methods=['GET'])
@login_required
def ai_history_route():
    """Retrieve AI history log."""
    user_id = session.get('user_id')
    lang_filter = request.args.get('lang', None)
    type_filter = request.args.get('type', None)

    history = load_ai_history_func(user_id, language_filter=lang_filter, request_type_filter=type_filter)
    return jsonify({'success': True, 'history': history})

@auth_bp.route('/ai/clear-history', methods=['POST'])
@login_required
def ai_clear_history_route():
    """Clear user AI request history."""
    user_id = session.get('user_id')
    count = clear_ai_history_func(user_id)
    return jsonify({'success': True, 'message': f'Cleared {count} AI history records.'})

@auth_bp.route('/ai/history/<int:history_id>/delete', methods=['POST'])
@login_required
def ai_delete_history_entry_route(history_id):
    """Delete single AI history entry."""
    user_id = session.get('user_id')
    deleted = delete_ai_history_entry(history_id, user_id)
    if deleted:
        return jsonify({'success': True, 'message': 'AI history entry deleted.'})
    return jsonify({'success': False, 'message': 'History entry not found.'}), 404


# --- Phase 8: System Integration & Dashboard Routes ---

@auth_bp.route('/dashboard/analytics', methods=['GET'])
@login_required
def dashboard_analytics_route():
    """Retrieve real-time platform analytics."""
    user_id = session.get('user_id')
    stats = load_statistics(user_id)
    return jsonify({'success': True, 'analytics': stats})

@auth_bp.route('/dashboard/activity', methods=['GET'])
@login_required
def dashboard_activity_route():
    """Retrieve live activity timeline feed."""
    user_id = session.get('user_id')
    feed = get_activity_feed(user_id, limit=100)
    return jsonify({'success': True, 'activity': feed})

@auth_bp.route('/dashboard/search', methods=['GET'])
@login_required
def dashboard_search_route():
    """Global search across presentations, compiler, AI, and whiteboard."""
    user_id = session.get('user_id')
    query = request.args.get('q', '')
    results = search_everything(user_id, query)
    return jsonify({'success': True, 'query': query, 'results': results})

@auth_bp.route('/dashboard/notifications', methods=['GET'])
@login_required
def dashboard_notifications_route():
    """Retrieve user notifications."""
    user_id = session.get('user_id')
    unread_only = request.args.get('unread', 'false').lower() == 'true'
    notifs = get_notifications(user_id, unread_only=unread_only)
    return jsonify({'success': True, 'notifications': notifs})

@auth_bp.route('/dashboard/notifications/mark-read', methods=['POST'])
@login_required
def dashboard_mark_notifications_read_route():
    """Mark all user notifications as read."""
    user_id = session.get('user_id')
    count = mark_notifications_read(user_id)
    return jsonify({'success': True, 'message': f'Marked {count} notifications as read.'})

@auth_bp.route('/dashboard/recent', methods=['GET'])
@login_required
def dashboard_recent_route():
    """Retrieve recent user files across all modules."""
    user_id = session.get('user_id')
    recent = load_recent_files(user_id)
    return jsonify({'success': True, 'recent_files': recent})

@auth_bp.route('/dashboard/status', methods=['GET'])
@login_required
def dashboard_status_route():
    """Retrieve system, voice, and session status."""
    user_id = session.get('user_id')
    sess_info = load_current_session(user_id)
    return jsonify({'success': True, 'session': sess_info})

@auth_bp.route('/dashboard/sync', methods=['POST'])
@login_required
def dashboard_sync_route():
    """Synchronize module states."""
    user_id = session.get('user_id')
    data = request.get_json() or {}
    res = sync_modules(user_id, data)
    return jsonify(res)

# --- Phase 7: Interactive Whiteboard Routes ---

@auth_bp.route('/whiteboard/save', methods=['POST'])
@login_required
def whiteboard_save_route():
    """Save or update whiteboard drawing state."""
    user_id = session.get('user_id')
    data = request.get_json(silent=True) or {}
    drawing_name = data.get('drawing_name', 'Untitled Drawing')
    drawing_json = data.get('drawing_json', '{}')
    image_base64 = data.get('image_base64') or data.get('image_path')
    drawing_id = data.get('drawing_id')
    try:
        did = save_whiteboard_drawing(user_id, drawing_name, drawing_json, image_base64, drawing_id)
        return jsonify({'success': True, 'message': 'Whiteboard drawing saved successfully.', 'drawing_id': did})
    except Exception as e:
        return jsonify({'success': False, 'message': f"Failed to save whiteboard drawing: {e}"}), 500

@auth_bp.route('/whiteboard/history', methods=['GET'])
@login_required
def whiteboard_history_route():
    """Retrieve saved whiteboard drawings for user."""
    user_id = session.get('user_id')
    limit = request.args.get('limit', 50, type=int)
    drawings = get_user_drawings(user_id, limit=limit)
    return jsonify({'success': True, 'drawings': drawings, 'history': drawings})

@auth_bp.route('/whiteboard/load/<int:drawing_id>', methods=['GET'])
@login_required
def whiteboard_load_route(drawing_id):
    """Retrieve single saved whiteboard drawing."""
    user_id = session.get('user_id')
    drawing = get_drawing_by_id(drawing_id, user_id)
    if not drawing:
        return jsonify({'success': False, 'message': 'Drawing not found.'}), 404
    return jsonify({'success': True, 'drawing': drawing})

@auth_bp.route('/whiteboard/delete/<int:drawing_id>', methods=['POST', 'DELETE'])
@login_required
def whiteboard_delete_route(drawing_id):
    """Delete a saved whiteboard drawing."""
    user_id = session.get('user_id')
    success = delete_drawing_record(drawing_id, user_id)
    return jsonify({'success': success, 'message': 'Whiteboard drawing deleted.' if success else 'Drawing not found.'})

@auth_bp.route('/whiteboard/stats', methods=['GET'])
@login_required
def whiteboard_stats_route():
    """Retrieve whiteboard statistics."""
    user_id = session.get('user_id')
    stats = get_whiteboard_stats(user_id)
    return jsonify({'success': True, 'stats': stats})

# --- Phase 9: Session Management, Reports, Backups & Analytics Routes ---

@auth_bp.route('/session', methods=['GET'])
@login_required
def session_page():
    """Render Session Management, Reports & Analytics Control Panel."""
    user_id = session.get('user_id')
    current_user = get_user_by_id(user_id)
    return render_template('session.html', current_user=current_user)

@auth_bp.route('/session/start', methods=['POST'])
@login_required
def session_start_route():
    """Start classroom session."""
    user_id = session.get('user_id')
    v_verified = session.get('voice_verified', False)
    sess_id = start_session(user_id, voice_verified=v_verified)
    session['active_session_id'] = sess_id
    return jsonify({'success': True, 'session_id': sess_id})

@auth_bp.route('/session/save', methods=['POST'])
@login_required
def session_save_route():
    """Auto-save session state."""
    user_id = session.get('user_id')
    sess_id = session.get('active_session_id')
    data = request.get_json() or {}
    res = save_session(sess_id, user_id, data)
    if 'session_id' in res:
        session['active_session_id'] = res['session_id']
    return jsonify(res)

@auth_bp.route('/session/restore', methods=['GET'])
@login_required
def session_restore_route():
    """Restore previous session state."""
    user_id = session.get('user_id')
    sess_id = request.args.get('session_id', type=int)
    res = restore_session(user_id, session_id=sess_id)
    return jsonify(res)

@auth_bp.route('/session/end', methods=['POST'])
@login_required
def session_end_route():
    """End active session."""
    user_id = session.get('user_id')
    sess_id = session.get('active_session_id')
    res = end_session(sess_id, user_id)
    session.pop('active_session_id', None)
    return jsonify(res)

@auth_bp.route('/session/history', methods=['GET'])
@login_required
def session_history_route():
    """Fetch session history."""
    user_id = session.get('user_id')
    history = get_session_history_db(user_id, limit=100)
    return jsonify({'success': True, 'history': history})

@auth_bp.route('/session/report', methods=['POST'])
@login_required
def session_report_route():
    """Generate PDF session report."""
    user_id = session.get('user_id')
    sess_id = session.get('active_session_id')
    res = generate_report(user_id, session_id=sess_id)
    return jsonify(res)

@auth_bp.route('/session/report/download/<int:report_id>', methods=['GET'])
@login_required
def session_report_download(report_id):
    """Download PDF report file."""
    user_id = session.get('user_id')
    reports = get_user_reports_db(user_id)
    target = next((r for r in reports if r['id'] == report_id), None)
    if not target:
        flash("Report not found.", "danger")
        return redirect(url_for('auth.session_page'))
    report_file_path = os.path.join(Config.REPORT_FOLDER, target['report_path'])
    if not os.path.exists(report_file_path):
        flash("Report file missing from storage.", "danger")
        return redirect(url_for('auth.session_page'))
    return send_file(report_file_path, as_attachment=True, download_name=target['report_name'])

@auth_bp.route('/session/backup', methods=['POST'])
@login_required
def session_backup_route():
    """Create manual data backup."""
    user_id = session.get('user_id')
    data = request.get_json() or {}
    b_name = data.get('backup_name')
    res = create_backup(user_id, backup_name=b_name)
    return jsonify(res)

@auth_bp.route('/session/restore-backup/<int:backup_id>', methods=['POST'])
@login_required
def session_restore_backup_route(backup_id):
    """Restore from backup archive."""
    user_id = session.get('user_id')
    res = restore_backup(user_id, backup_id)
    return jsonify(res)

@auth_bp.route('/session/delete-backup/<int:backup_id>', methods=['POST'])
@login_required
def session_delete_backup_route(backup_id):
    """Delete backup archive."""
    user_id = session.get('user_id')
    deleted = delete_backup(backup_id, user_id)
    return jsonify({'success': deleted})

@auth_bp.route('/session/statistics', methods=['GET'])
@login_required
def session_statistics_route():
    """Retrieve Chart.js visualization datasets."""
    user_id = session.get('user_id')
    stats = load_session_stats_func(user_id)
    backups = get_user_backups_db(user_id)
    reports = get_user_reports_db(user_id)
    return jsonify({'success': True, 'statistics': stats, 'backups': backups, 'reports': reports})

@auth_bp.route('/session/unrecovered', methods=['GET'])
@login_required
def session_unrecovered_route():
    """Check for active unclosed session."""
    user_id = session.get('user_id')
    unrec = check_unrecovered_session(user_id)
    return jsonify({'success': True, 'unrecovered': unrec})

# --- Phase 10: System Diagnostics, Health & Management Routes ---

@auth_bp.route('/health', methods=['GET'])
def health_check_route():
    """Health check endpoint returning system diagnostics summary."""
    health_data = system_health()
    status_code = 200 if health_data['overall_status'] == 'Healthy' else 503
    return jsonify(health_data), status_code

@auth_bp.route('/system/status', methods=['GET'])
@login_required
def system_status_route():
    """Detailed system status diagnostic endpoint."""
    return jsonify(system_health())

@auth_bp.route('/system/logs', methods=['GET'])
@login_required
def system_logs_route():
    """Fetch system log tail summaries."""
    log_name = request.args.get('log', 'application.log')
    log_path = os.path.join(Config.LOGS_DIR, log_name)
    if not os.path.exists(log_path):
        return jsonify({'success': False, 'message': f"Log file '{log_name}' not found."}), 404
    
    with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()[-100:]
    return jsonify({'success': True, 'log': log_name, 'lines': lines})

@auth_bp.route('/system/version', methods=['GET'])
def system_version_route():
    """Return version details."""
    return jsonify(get_version())

@auth_bp.route('/system/about', methods=['GET'])
def system_about_route():
    """Return system architecture description."""
    return jsonify({
        "success": True,
        "application": "Voice-Controlled Smart Classroom Platform",
        "features": [
            "User Authentication",
            "SpeechBrain + MFCC Voice Verification",
            "Offline Vosk Voice Commands",
            "PDF/PPT Presentation Viewer",
            "Monaco Editor + Judge0 Multi-Language Compiler (Python, C++, Java)",
            "Google Gemini AI Debugging Assistant",
            "Fabric.js Interactive Smart Whiteboard",
            "60s Auto-Save & Crash Auto-Recovery",
            "PDF Reports & System Backups",
            "Chart.js Usage Analytics"
        ],
        "version": "1.0.0-final"
    })
