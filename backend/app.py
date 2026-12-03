"""Flask application factory for the CampusConnect Pro API."""
import os
import sys

# Allow `python backend/app.py` / `cd backend && python app.py` as well as `python -m backend.app`
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from celery.schedules import crontab  # noqa: E402
from flask import Flask, jsonify  # noqa: E402
from flask_cors import CORS  # noqa: E402
from flask_security import SQLAlchemyUserDatastore  # noqa: E402
from flask_security.utils import hash_password  # noqa: E402

from backend.config import Config, DEV_SECRET_KEY, DEV_PASSWORD_SALT  # noqa: E402
from backend.extensions import db, celery, security, cache  # noqa: E402
from backend.models import User, Role  # noqa: E402

CELERY_BEAT_SCHEDULE = {
    'send-daily-reminders': {
        'task': 'backend.tasks.send_daily_reminder',
        'schedule': crontab(hour=9, minute=0),  # every day at 9 AM
    },
    'generate-monthly-report': {
        'task': 'backend.tasks.generate_monthly_report',
        'schedule': crontab(day_of_month=1, hour=0, minute=0),  # 1st of every month
    },
    'send-student-monthly-report': {
        'task': 'backend.tasks.send_student_monthly_report',
        'schedule': crontab(day_of_month=1, hour=0, minute=30),  # 1st of every month, 12:30 AM
    },
}


def add_missing_columns():
    """db.create_all() never adds columns to existing tables, so databases created before
    the AI features get the new columns added here (lightweight SQLite migration)."""
    from sqlalchemy import inspect, text
    new_columns = {
        'student_profile': ['resume_filename VARCHAR(255)', 'resume_text TEXT', 'skills TEXT', 'embedding TEXT'],
        'placement_drive': ['embedding TEXT'],
    }
    inspector = inspect(db.engine)
    for table, columns in new_columns.items():
        existing = {c['name'] for c in inspector.get_columns(table)}
        for col in columns:
            if col.split()[0] not in existing:
                db.session.execute(text(f'ALTER TABLE {table} ADD COLUMN {col}'))
    db.session.commit()


def init_celery(app):
    class FlaskTask(celery.Task):
        """Run every task inside the Flask application context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = FlaskTask
    celery.conf.update(
        broker_url=app.config['CELERY_BROKER_URL'],
        result_backend=app.config['CELERY_RESULT_BACKEND'],
        broker_connection_retry_on_startup=True,
        beat_schedule=CELERY_BEAT_SCHEDULE,
    )


def register_blueprints(app):
    from backend.routes.auth import auth_bp
    from backend.routes.admin import admin_bp
    from backend.routes.company import company_bp
    from backend.routes.student import student_bp
    from backend.routes.chat import chat_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(company_bp, url_prefix='/api/company')
    app.register_blueprint(student_bp, url_prefix='/api/student')
    app.register_blueprint(chat_bp, url_prefix='/api/chat')


def seed_roles_and_admin(app, user_datastore):
    user_datastore.find_or_create_role(name='admin', description='System Admin')
    user_datastore.find_or_create_role(name='company', description='Recruiter')
    user_datastore.find_or_create_role(name='student', description='Job Seeker')
    admin_email = app.config['DEFAULT_ADMIN_EMAIL']
    if not user_datastore.find_user(email=admin_email):
        user_datastore.create_user(
            email=admin_email,
            password=hash_password(app.config['DEFAULT_ADMIN_PASSWORD']),
            active=True,
            roles=['admin'],
        )
    db.session.commit()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if not app.config.get('TESTING') and (app.config['SECRET_KEY'] == DEV_SECRET_KEY
                                          or app.config['SECURITY_PASSWORD_SALT'] == DEV_PASSWORD_SALT):
        app.logger.warning('Using development SECRET_KEY / SECURITY_PASSWORD_SALT. '
                           'Set real values in .env before deploying.')

    # Folders for the database, uploaded resumes and CSV exports
    from backend.config import INSTANCE_DIR
    for folder in (INSTANCE_DIR, app.config['RESUME_UPLOAD_FOLDER'], app.config['EXPORT_FOLDER']):
        os.makedirs(folder, exist_ok=True)

    db.init_app(app)
    init_celery(app)
    user_datastore = SQLAlchemyUserDatastore(db, User, Role)
    security.init_app(app, user_datastore)
    cache.init_app(app)
    CORS(app, resources={r'/api/*': {'origins': app.config['FRONTEND_URL']}}, supports_credentials=True)

    register_blueprints(app)

    from backend.commands import register_commands
    register_commands(app)

    @app.errorhandler(413)
    def file_too_large(_err):
        return jsonify({'message': 'File is too large (max 5 MB)'}), 413

    @app.route('/')
    @app.route('/api/health')
    def health():
        return jsonify({'status': 'ok', 'service': 'campusconnect-pro-api'})

    with app.app_context():
        db.create_all()
        add_missing_columns()
        seed_roles_and_admin(app, user_datastore)

    return app


if __name__ == '__main__':
    create_app().run(
        host=os.environ.get('FLASK_RUN_HOST', '127.0.0.1'),
        port=int(os.environ.get('FLASK_RUN_PORT', 5001)),
        debug=os.environ.get('FLASK_DEBUG', '1') == '1',
    )
