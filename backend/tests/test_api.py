"""Tests for authentication, student, company and admin endpoints."""
from backend.extensions import db
from backend.models import PlacementDrive, SystemJobLog


def test_health(api):
    res = api.get('/api/health')
    assert res.status_code == 200
    assert res.json['status'] == 'ok'


# ---------------- Authentication ----------------

def test_student_can_register_and_login(api):
    token = api.register_student('s@x.com')
    res = api.get('/api/auth/profile', token)
    assert res.json['role'] == 'student'


def test_wrong_password_is_rejected(api):
    api.register_student('s@x.com')
    res = api.post('/api/auth/login', json={'email': 's@x.com', 'password': 'nope'})
    assert res.status_code == 401


def test_company_needs_approval_before_login(api):
    api.post('/api/auth/register', json={'email': 'c@x.com', 'password': 'pw', 'role': 'company'})
    res = api.post('/api/auth/login', json={'email': 'c@x.com', 'password': 'pw'})
    assert res.status_code == 403


def test_duplicate_registration_is_rejected(api):
    api.register_student('s@x.com')
    res = api.post('/api/auth/register', json={'email': 's@x.com', 'password': 'pw', 'role': 'student'})
    assert res.status_code == 400


def test_role_protection(api):
    student = api.register_student('s@x.com')
    assert api.get('/api/admin/stats', student).status_code == 403
    assert api.get('/api/company/drives', student).status_code == 403


# ---------------- Student profile & applications ----------------

def test_profile_cgpa_is_stored_as_number(api):
    token = api.register_student('s@x.com')
    assert api.post('/api/student/profile', token, json={'cgpa': '8.7'}).status_code == 200
    assert api.get('/api/student/profile', token).json['cgpa'] == 8.7


def test_profile_rejects_invalid_cgpa(api):
    token = api.register_student('s@x.com')
    assert api.post('/api/student/profile', token, json={'cgpa': 'abc'}).status_code == 400
    assert api.post('/api/student/profile', token, json={'cgpa': '42'}).status_code == 400


def test_apply_happy_path_and_duplicate(api):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company)
    student = api.register_student('s@x.com', cgpa=8.0)
    assert api.post(f'/api/student/apply/{drive}', student).status_code == 201
    assert api.post(f'/api/student/apply/{drive}', student).status_code == 400
    assert api.get('/api/student/my-applications', student).json[0]['status'] == 'Applied'


def test_cannot_apply_when_ineligible(api):
    company = api.register_company('c@x.com')
    low_cgpa = api.create_drive(company, criteria_cgpa=9.0)
    other_branch = api.create_drive(company, title='Design', criteria_branch='Mechanical')
    student = api.register_student('s@x.com', cgpa=8.0)
    assert 'CGPA' in api.post(f'/api/student/apply/{low_cgpa}', student).json['message']
    assert api.post(f'/api/student/apply/{other_branch}', student).status_code == 400


def test_cannot_apply_to_closed_or_expired_drive(api):
    company = api.register_company('c@x.com')
    closed = api.create_drive(company, status='Closed')
    expired = api.create_drive(company, title='Old', days=-1)
    student = api.register_student('s@x.com')
    assert api.post(f'/api/student/apply/{closed}', student).status_code == 400
    assert api.post(f'/api/student/apply/{expired}', student).status_code == 400


def test_drive_is_open_on_its_deadline_day(api):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company, days=0)
    student = api.register_student('s@x.com')
    assert api.post(f'/api/student/apply/{drive}', student).status_code == 201


def test_company_eligibility_is_cached_per_student(api):
    company = api.register_company('c@x.com')
    api.create_drive(company, criteria_cgpa=7.0)
    strong = api.register_student('a@x.com', cgpa=9.0)
    weak = api.register_student('b@x.com', cgpa=5.0)
    assert api.get('/api/student/companies', strong).json[0]['has_eligible_drives'] is True
    assert api.get('/api/student/companies', weak).json[0]['has_eligible_drives'] is False


def test_student_cache_refreshes_after_profile_change(api):
    company = api.register_company('c@x.com')
    api.create_drive(company, criteria_cgpa=7.0)
    student = api.register_student('s@x.com', cgpa=5.0)
    assert api.get('/api/student/companies', student).json[0]['has_eligible_drives'] is False
    api.post('/api/student/profile', student, json={'cgpa': 8.0})
    assert api.get('/api/student/companies', student).json[0]['has_eligible_drives'] is True


def test_student_notifications_only_show_own_exports(app, api):
    student = api.register_student('s@x.com')
    with app.app_context():
        db.session.add(SystemJobLog(job_name='Export CSV', status='Success',
                                    message='Exported data for s (student #1) (File: a.csv)'))
        db.session.add(SystemJobLog(job_name='Export CSV', status='Success',
                                    message='Exported data for t (student #2) (File: b.csv)'))
        db.session.commit()
    res = api.get('/api/student/notifications', student)
    assert res.status_code == 200
    assert [n['message'] for n in res.json] == ['Exported data for s (student #1) (File: a.csv)']


# ---------------- Company ----------------

def test_unapproved_company_cannot_create_drive(app, api):
    token = api.register_company('c@x.com')
    with app.app_context():
        from backend.models import CompanyProfile
        CompanyProfile.query.first().status = 'Pending'
        db.session.commit()
    res = api.post('/api/company/drives', token, json={'title': 't', 'description': 'd', 'deadline': '2030-01-01'})
    assert res.status_code == 403


def test_company_cannot_see_other_company_applicants(api):
    owner = api.register_company('c1@x.com', name='One')
    other = api.register_company('c2@x.com', name='Two')
    drive = api.create_drive(owner)
    assert api.get(f'/api/company/drive/{drive}/applications', other).status_code == 403


def test_application_status_validation_and_placed_flag(api):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company)
    student = api.register_student('s@x.com')
    api.post(f'/api/student/apply/{drive}', student)
    app_id = api.get(f'/api/company/drive/{drive}/applications', company).json[0]['id']

    assert api.post(f'/api/company/application/{app_id}/status', company, json={'status': 'Hired!'}).status_code == 400
    api.post(f'/api/company/application/{app_id}/status', company, json={'status': 'Selected'})
    assert api.get('/api/auth/profile', student).json['status'] == 'Placed'
    api.post(f'/api/company/application/{app_id}/status', company, json={'status': 'Waitlist'})
    assert api.get('/api/auth/profile', student).json['status'] == 'Active'


def test_editing_drive_resets_its_embedding(app, api):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company)
    with app.app_context():
        db.session.get(PlacementDrive, drive).embedding = '{"model": "x", "vector": [1]}'
        db.session.commit()
    api.put(f'/api/company/drives/{drive}', company, json={'requirements': 'Java'})
    with app.app_context():
        assert db.session.get(PlacementDrive, drive).embedding is None


# ---------------- Admin ----------------

def test_admin_stats_refresh_after_drive_closes(api, admin_token):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company)
    assert api.get('/api/admin/stats', admin_token).json['active_drives'] == 1
    api.post(f'/api/company/drives/{drive}/status', company, json={'status': 'Closed'})
    assert api.get('/api/admin/stats', admin_token).json['active_drives'] == 0
