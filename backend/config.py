"""Application configuration.

Every setting can be overridden with an environment variable or a `.env` file in the
project root (see `.env.example`). The defaults are meant for local development only.
"""
import os

# Project root (folder that contains backend/ and frontend/). Paths are built from here so
# the Flask app and the Celery worker use the same files no matter where they are started.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, '.env'))
except ImportError:  # python-dotenv is optional
    pass


def _env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


# Development-only fallbacks. Changing the salt invalidates existing password hashes,
# so production deployments must set their own values from day one.
DEV_SECRET_KEY = 'my-college-project-key-456'
DEV_PASSWORD_SALT = 'my-salt-123'


class Config:
    # --- Core ---
    SECRET_KEY = os.environ.get('SECRET_KEY', DEV_SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///' + os.path.join(INSTANCE_DIR, 'ppa.db'))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:5173')  # allowed CORS origin

    # --- Authentication (Flask-Security) ---
    SECURITY_PASSWORD_SALT = os.environ.get('SECURITY_PASSWORD_SALT', DEV_PASSWORD_SALT)
    SECURITY_REGISTERABLE = True
    SECURITY_SEND_REGISTER_EMAIL = False
    SECURITY_CSRF_IGNORE_UNAUTH_ENDPOINTS = True
    WTF_CSRF_ENABLED = False  # token-authenticated JSON API
    # Admin account created on first start if it does not exist
    DEFAULT_ADMIN_EMAIL = os.environ.get('DEFAULT_ADMIN_EMAIL', 'admin@institute.com')
    DEFAULT_ADMIN_PASSWORD = os.environ.get('DEFAULT_ADMIN_PASSWORD', 'admin')

    # --- Redis: Celery broker/results and response cache ---
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379')
    CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', f'{REDIS_URL}/0')
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', f'{REDIS_URL}/0')
    CACHE_TYPE = os.environ.get('CACHE_TYPE', 'RedisCache')
    CACHE_REDIS_URL = os.environ.get('CACHE_REDIS_URL', f'{REDIS_URL}/1')

    # --- Email (SMTP; MailHog on port 1025 in development) ---
    MAIL_SERVER = os.environ.get('MAIL_SERVER', '127.0.0.1')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 1025))
    MAIL_USE_TLS = _env_bool('MAIL_USE_TLS')
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@myinstitute.com')
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'placement@institute.com')  # monthly reports
    GCHAT_WEBHOOK_URL = os.environ.get('GCHAT_WEBHOOK_URL')  # optional admin notifications

    # --- Files ---
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB upload limit
    RESUME_UPLOAD_FOLDER = os.environ.get('RESUME_UPLOAD_FOLDER', os.path.join(INSTANCE_DIR, 'resumes'))
    EXPORT_FOLDER = os.environ.get('EXPORT_FOLDER', INSTANCE_DIR)  # student CSV exports

    # --- AI placement assistant (needs ANTHROPIC_API_KEY; otherwise retrieval-only answers) ---
    CHAT_MODEL = os.environ.get('CHAT_MODEL', 'claude-opus-5-5')
    CHAT_EFFORT = os.environ.get('CHAT_EFFORT', 'low')  # low | medium | high
    CHAT_RATE_LIMIT = int(os.environ.get('CHAT_RATE_LIMIT', 20))  # questions per student per window
    CHAT_RATE_WINDOW_SECONDS = int(os.environ.get('CHAT_RATE_WINDOW_SECONDS', 600))


class TestConfig(Config):
    """Used by the test suite: in-memory cache, no Redis, no external services."""
    TESTING = True
    CACHE_TYPE = 'SimpleCache'
    SECURITY_PASSWORD_HASH = 'plaintext'  # fast tests
    SECURITY_PASSWORD_SCHEMES = ['plaintext']
    SECURITY_DEPRECATED_PASSWORD_SCHEMES = []
