import os
import sys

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


from flask import Flask, render_template, redirect, url_for, session, flash, request
from config import Config
from backend.database import create_tables, get_user_by_id
from backend.auth import auth_bp
from backend.utils import login_required

def create_app(config_class=Config):
    """
    Application factory for Voice-Controlled Smart Classroom.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize app directories and rotating logger (logs/application.log)
    config_class.init_app(app)

    # Ensure database schema is initialized
    try:
        create_tables()
    except Exception as e:
        app.logger.error(f"Failed to initialize database schema: {e}")

    # Register Authentication Blueprint
    app.register_blueprint(auth_bp, url_prefix='')

    # Inject authenticated user data into Jinja2 templates
    @app.context_processor
    def inject_user():
        if 'user_id' in session:
            user = get_user_by_id(session['user_id'])
            return dict(current_user=user)
        return dict(current_user=None)

    # --- Core Application Routes ---

    @app.route('/')
    def index():
        """Root route: Redirect to dashboard if authenticated, otherwise login."""
        if 'user_id' in session:
            return redirect(url_for('dashboard'))
        return redirect(url_for('auth.login'))

    @app.route('/dashboard')
    @login_required
    def dashboard():
        """Smart Classroom Main Dashboard View."""
        user_id = session.get('user_id')
        user = get_user_by_id(user_id)
        return render_template('dashboard.html', user=user)

    @app.route('/profile')
    @login_required
    def profile():
        """User Profile View."""
        user_id = session.get('user_id')
        user = get_user_by_id(user_id)
        return render_template('profile.html', user=user)

    @app.route('/compiler')
    @login_required
    def compiler_view():
        """Redirect legacy compiler route to unified dashboard compiler section."""
        return redirect('/dashboard#compiler-section')

    @app.route('/whiteboard')
    @login_required
    def whiteboard_view():
        """Redirect legacy whiteboard route to unified dashboard whiteboard section."""
        return redirect('/dashboard#whiteboard-section')


    @app.route('/session_view')
    @login_required
    def session_view():
        """Session Management, Reports & Analytics View."""
        user_id = session.get('user_id')
        user = get_user_by_id(user_id)
        return render_template('session.html', current_user=user)

    # --- Global HTTP Error Handlers ---

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template(
            'error.html',
            error_code=404,
            message="The page or resource you are looking for could not be found."
        ), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        app.logger.error(f"500 Internal Server Error: {e}")
        return render_template(
            'error.html',
            error_code=500,
            message="An internal server error occurred. Our engineering team has logged this issue."
        ), 500

    @app.errorhandler(413)
    def request_entity_too_large(e):
        flash("File upload too large. Maximum permitted file size is 5 MB.", "danger")
        return redirect(request.referrer or url_for('dashboard'))

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
