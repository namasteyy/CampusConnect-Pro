import os

# Project root (folder that contains backend/ and frontend/). Paths are built from here so
# the Flask app and the Celery worker use the same files no matter where they are started.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')

# Our main configuration class
class Config:
    # Use environment variables if they exist, otherwise use these defaults
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'my-college-project-key-456'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///' + os.path.join(INSTANCE_DIR, 'ppa.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Password hashing salt
    SECURITY_PASSWORD_SALT = 'my-salt-123'
    SECURITY_REGISTERABLE = True
    SECURITY_SEND_REGISTER_EMAIL = False
    WTF_CSRF_ENABLED = False # Disable CSRF for our API
    
    # Background task settings (Redis)
    CELERY_BROKER_URL = 'redis://localhost:6379/0'
    CELERY_RESULT_BACKEND = 'redis://localhost:6379/0'

    # Email server settings (SMTP)
    MAIL_SERVER = os.environ.get('MAIL_SERVER', '127.0.0.1')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 1025))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'false').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@myinstitute.com')
    
    # Admin email for placement reports
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'placement@institute.com')

    # Webhook for Google Chat (Google Apps Script or similar)
    GCHAT_WEBHOOK_URL = os.environ.get('GCHAT_WEBHOOK_URL')

    # Simple caching using Redis
    CACHE_TYPE = 'RedisCache'
    CACHE_REDIS_URL = 'redis://localhost:6379/1'
    
    SECURITY_CSRF_IGNORE_UNAUTH_ENDPOINTS = True

    # Resume uploads (used for AI matching)
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB upload limit
    RESUME_UPLOAD_FOLDER = os.path.join(INSTANCE_DIR, 'resumes')
    EXPORT_FOLDER = INSTANCE_DIR  # student CSV exports

    # AI placement assistant (RAG chatbot). Needs ANTHROPIC_API_KEY in the environment;
    # without it the assistant answers in "retrieval only" mode (shows matching sources).
    CHAT_MODEL = os.environ.get('CHAT_MODEL', 'claude-opus-5-5')
    CHAT_EFFORT = os.environ.get('CHAT_EFFORT', 'low')  # low | medium | high
    CHAT_RATE_LIMIT = int(os.environ.get('CHAT_RATE_LIMIT', 20))  # questions per window per student
    CHAT_RATE_WINDOW_SECONDS = 600
