"""Tests for Celery background jobs and the Flask CLI management commands."""
import os

import pytest

from backend import tasks
from backend.extensions import celery, db
from backend.models import Application, PlacementDrive, StudentProfile, SystemJobLog, User


@pytest.fixture
def sent_mail(monkeypatch):
    """Capture emails instead of talking to an SMTP server."""
    outbox = []
    monkeypatch.setattr(tasks, 'send_mail', lambda to, subject, body, **kw: outbox.append((to, subject)) or True)
    return outbox


def test_all_scheduled_tasks_are_registered():
    registered = set(celery.tasks.keys())
    assert {'backend.tasks.export_drives_csv', 'backend.tasks.send_daily_reminder',
            'backend.tasks.generate_monthly_report', 'backend.tasks.send_student_monthly_report'} <= registered
    for entry in celery.conf.beat_schedule.values():
        assert entry['task'] in registered


def test_celery_worker_module_exposes_app_and_tasks():
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'celery_worker.py')
    source = open(path, encoding='utf-8').read()
    assert 'from backend.extensions import celery' in source  # used by `celery -A celery_worker.celery`
    assert 'from backend import tasks' in source               # registers the tasks with the worker


def test_export_csv_writes_file_and_logs(app, api, sent_mail):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company)
    student = api.register_student('s@x.com')
    api.post(f'/api/student/apply/{drive}', student)

    with app.app_context():
        student_id = StudentProfile.query.first().id
        tasks.export_drives_csv.run(student_id)
        log = SystemJobLog.query.filter_by(job_name='Export CSV').one()
        assert f'(student #{student_id})' in log.message

    files = os.listdir(app.config['EXPORT_FOLDER'])
    assert len(files) == 1 and files[0].startswith(f'my_export_{student_id}_')
    assert sent_mail == [('s@x.com', 'Export Work Finished!')]
    assert api.get('/api/student/export/download', student).status_code == 200


def test_daily_reminder_emails_unplaced_students(app, api, sent_mail):
    company = api.register_company('c@x.com')
    api.create_drive(company, days=2)
    api.register_student('s@x.com')
    with app.app_context():
        assert tasks.send_daily_reminder.run() == 'Done sending 1 reminders'
    assert sent_mail[0][0] == 's@x.com'


def test_monthly_reports(app, api, sent_mail):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company)
    student = api.register_student('s@x.com')
    api.post(f'/api/student/apply/{drive}', student)
    with app.app_context():
        tasks.generate_monthly_report.run()
        assert tasks.send_student_monthly_report.run() == 'Sent monthly reports to 1 students'
    assert [to for to, _ in sent_mail] == [app.config['ADMIN_EMAIL'], 's@x.com']


# ---------------- CLI ----------------

def test_seed_demo_is_idempotent(app):
    runner = app.test_cli_runner()
    for _ in range(2):
        result = runner.invoke(args=['seed-demo'])
        assert result.exit_code == 0, result.output
    with app.app_context():
        assert PlacementDrive.query.count() == 3
        assert StudentProfile.query.count() == 2
        assert Application.query.count() == 0


def test_create_admin_and_reset_password(app, api):
    runner = app.test_cli_runner()
    assert runner.invoke(args=['create-admin', '--email', 'boss@x.com', '--password', 'pw']).exit_code == 0
    assert api.get('/api/admin/stats', api.login('boss@x.com')).status_code == 200

    result = runner.invoke(args=['reset-password', 'boss@x.com', '--password', 'new-pw'])
    assert result.exit_code == 0
    assert api.login('boss@x.com', 'new-pw')
    assert runner.invoke(args=['reset-password', 'nobody@x.com', '--password', 'x']).exit_code != 0


def test_system_check(app):
    result = app.test_cli_runner().invoke(args=['system-check'])
    assert result.exit_code == 0
    assert 'admin@institute.com' in result.output


def test_blocked_user_cannot_log_in(app, api, admin_token):
    api.register_student('s@x.com')
    with app.app_context():
        user_id = User.query.filter_by(email='s@x.com').first().id
    assert api.post(f'/api/admin/users/{user_id}/block', admin_token).status_code == 200
    assert api.post('/api/auth/login', json={'email': 's@x.com', 'password': 'pw'}).status_code == 403
    api.post(f'/api/admin/users/{user_id}/unblock', admin_token)
    assert api.login('s@x.com')
    with app.app_context():
        db.session.remove()
