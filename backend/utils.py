import os
import re
import uuid
import logging
import functools
from flask import session, redirect, url_for, flash, request, jsonify
from werkzeug.utils import secure_filename
from config import Config

logger = logging.getLogger('app_logger')

def validate_password_complexity(password):
    """
    Validate password strength according to Phase 2 rules:
    - Minimum 8 characters
    - One uppercase letter
    - One lowercase letter
    - One number
    - One special character
    """
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number."
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character (!@#$%^&*(),.?\":{}|<>)."
    return True, ""

def validate_username(username):
    """
    Validate username format:
    - Minimum 3 characters
    - Maximum 20 characters
    - Only alphanumeric and underscores allowed
    """
    if not username or len(username) < 3:
        return False, "Username must be at least 3 characters long."
    if len(username) > 20:
        return False, "Username cannot exceed 20 characters."
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return False, "Username can only contain alphanumeric characters and underscores."
    return True, ""

def validate_email(email):
    """Validate email address with strict regex pattern."""
    if not email:
        return False, "Email address is required."
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False, "Please enter a valid email address."
    return True, ""

def allowed_file(filename, allowed_extensions):
    """Check if uploaded file has an allowed extension."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def save_uploaded_file(file, destination_folder):
    """Securely save uploaded file with unique UUID prefix to prevent collisions."""
    filename = secure_filename(file.filename)
    unique_filename = f"{uuid.uuid4().hex}_{filename}"
    os.makedirs(destination_folder, exist_ok=True)
    
    file_path = os.path.join(destination_folder, unique_filename)
    file.save(file_path)
    return unique_filename

def save_profile_picture(file):
    """
    Safely save an uploaded profile image with UUID filename.
    Allowed formats: JPG, JPEG, PNG.
    Saves inside static/uploads/profile/
    Returns filename string (e.g., '9c34ab9f.png').
    """
    if not file or file.filename == '':
        return 'default-profile.png'

    if not allowed_file(file.filename, Config.ALLOWED_IMAGE_EXTENSIONS):
        raise ValueError("Invalid file format. Allowed formats are: JPG, JPEG, PNG.")

    ext = file.filename.rsplit('.', 1)[1].lower()
    if ext == 'jpeg':
        ext = 'jpg'

    unique_filename = f"{uuid.uuid4().hex[:8]}.{ext}"
    destination_folder = Config.PROFILE_UPLOADS
    os.makedirs(destination_folder, exist_ok=True)
    file_path = os.path.join(destination_folder, unique_filename)
    file.save(file_path)
    return unique_filename


def login_required(f):
    """Decorator to enforce session authentication for protected routes."""
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            # Check if API or voice endpoint
            if request.path.startswith('/voice/') or request.path.startswith('/api/') or request.is_json:
                return jsonify({
                    'success': False,
                    'unauthorized': True,
                    'redirect': url_for('auth.login'),
                    'message': 'Please log in again.'
                }), 401
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function
