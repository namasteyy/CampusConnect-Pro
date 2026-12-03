"""Shared pytest fixtures: an isolated app per test plus helpers to create users and drives."""
import datetime

import pytest

from backend.app import create_app
from backend.config import TestConfig
from backend.extensions import db
from backend.models import PlacementDrive, User


@pytest.fixture
def app(tmp_path):
    class Config(TestConfig):
        SQLALCHEMY_DATABASE_URI = f'sqlite:///{tmp_path / "test.db"}'
        RESUME_UPLOAD_FOLDER = str(tmp_path / 'resumes')
        EXPORT_FOLDER = str(tmp_path / 'exports')

    app = create_app(Config)
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture(autouse=True)
def _reset_ai_state(monkeypatch):
    """Never call the real Claude API from tests and start each test with a clean rate limiter."""
    from backend.ai import assistant
    from backend.routes import chat
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    monkeypatch.setattr(assistant, '_client', None)
    chat._recent_requests.clear()


class Api:
    """Small helper around the Flask test client that keeps one auth token per user."""

    def __init__(self, app):
        self.app = app

    def client(self):
        return self.app.test_client(use_cookies=False)

    def request(self, method, url, token=None, **kwargs):
        headers = kwargs.pop('headers', {})
        if token:
            headers['Authentication-Token'] = token
        return getattr(self.client(), method)(url, headers=headers, **kwargs)

    def get(self, url, token=None, **kw):
        return self.request('get', url, token, **kw)

    def post(self, url, token=None, **kw):
        return self.request('post', url, token, **kw)

    def put(self, url, token=None, **kw):
        return self.request('put', url, token, **kw)

    def login(self, email, password='pw'):
        res = self.post('/api/auth/login', json={'email': email, 'password': password})
        assert res.status_code == 200, res.json
        return res.json['token']

    def register_student(self, email, cgpa=8.0, department='Computer Science', name=None, degree='B.Tech'):
        res = self.post('/api/auth/register', json={
            'email': email, 'password': 'pw', 'role': 'student', 'name': name or email.split('@')[0],
            'cgpa': cgpa, 'department': department, 'degree': degree})
        assert res.status_code == 201, res.json
        return self.login(email)

    def register_company(self, email, name='Acme', industry='Software'):
        res = self.post('/api/auth/register', json={
            'email': email, 'password': 'pw', 'role': 'company', 'name': name})
        assert res.status_code == 201, res.json
        with self.app.app_context():
            user = User.query.filter_by(email=email).first()
            user.active = True
            user.company_profile.status = 'Approved'
            user.company_profile.industry = industry
            db.session.commit()
        return self.login(email)

    def create_drive(self, company_token, title='Backend Developer', requirements='Python, Flask, SQL',
                     criteria_cgpa=7.0, criteria_branch='', days=10, status='Open'):
        deadline = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
        res = self.post('/api/company/drives', company_token, json={
            'title': title, 'description': f'{title} role building great software.',
            'requirements': requirements, 'criteria_cgpa': criteria_cgpa,
            'criteria_branch': criteria_branch, 'deadline': deadline})
        assert res.status_code == 201, res.json
        drive_id = res.json['id']
        with self.app.app_context():
            db.session.get(PlacementDrive, drive_id).status = status
            db.session.commit()
        return drive_id

    def upload_resume(self, token, text, filename='resume.txt'):
        import io
        return self.post('/api/student/resume', token, content_type='multipart/form-data',
                         data={'resume': (io.BytesIO(text.encode()), filename)})


@pytest.fixture
def api(app):
    return Api(app)


@pytest.fixture
def admin_token(api):
    return api.login('admin@institute.com', 'admin')
