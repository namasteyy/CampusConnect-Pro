"""Management commands, run with `flask --app backend.app <command>` from the project root."""
import datetime

import click
from flask import current_app
from flask.cli import with_appcontext
from flask_security.utils import hash_password

from backend.extensions import db, security
from backend.models import Application, CompanyProfile, PlacementDrive, StudentProfile, User

DEMO_PASSWORD = 'demo1234'


@click.command('create-admin')
@with_appcontext
@click.option('--email', prompt=True, help='Admin login email.')
@click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True, help='Admin password.')
def create_admin(email, password):
    """Create an admin user (or promote an existing user to admin)."""
    ds = security.datastore
    user = ds.find_user(email=email)
    if user is None:
        user = ds.create_user(email=email, password=hash_password(password), active=True)
    ds.add_role_to_user(user, 'admin')
    db.session.commit()
    click.echo(f'Admin ready: {email}')


@click.command('reset-password')
@with_appcontext
@click.argument('email')
@click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True, help='New password.')
def reset_password(email, password):
    """Set a new password for an existing user and re-activate the account."""
    user = User.query.filter_by(email=email).first()
    if user is None:
        raise click.ClickException(f'No user with email {email}')
    user.password = hash_password(password)
    user.active = True
    db.session.commit()
    click.echo(f'Password updated for {email}')


@click.command('seed-demo')
@with_appcontext
def seed_demo():
    """Create demo company, students and drives for local development (idempotent)."""
    ds = security.datastore
    deadline = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    def user(email, role):
        u = ds.find_user(email=email)
        if u is None:
            u = ds.create_user(email=email, password=hash_password(DEMO_PASSWORD), active=True)
            ds.add_role_to_user(u, role)
            db.session.flush()
        return u

    company_user = user('hr@democorp.com', 'company')
    company = company_user.company_profile or CompanyProfile(user_id=company_user.id, name='Demo Corp')
    company.status, company.industry = 'Approved', 'Software'
    company.website = 'https://democorp.example'
    company.description = 'Product company building developer tools.'
    db.session.add(company)
    db.session.flush()

    for email, name, cgpa, dept in [('asha@student.com', 'Asha Rao', 8.6, 'Computer Science'),
                                    ('ravi@student.com', 'Ravi Kumar', 7.4, 'Information Technology')]:
        u = user(email, 'student')
        if u.student_profile is None:
            db.session.add(StudentProfile(user_id=u.id, name=name, cgpa=cgpa, department=dept, degree='B.Tech'))

    drives = [
        ('Backend Developer Intern', 'Build REST APIs and background jobs.', 'Python, Flask, SQL, Docker, Git',
         7.0, 'Computer Science,Information Technology', '6 LPA', 1),
        ('Machine Learning Engineer', 'Train and deploy NLP models.', 'Python, PyTorch, scikit-learn, Pandas',
         8.0, '', '12 LPA', 14),
        ('Frontend Developer', 'Build responsive web apps.', 'JavaScript, Vue, HTML, CSS',
         6.5, '', '8 LPA', 21),
    ]
    for title, desc, reqs, cgpa, branches, package, days in drives:
        drive = PlacementDrive.query.filter_by(company_id=company.id, title=title).first()
        if drive is None:
            drive = PlacementDrive(company_id=company.id, title=title)
            db.session.add(drive)
        drive.description, drive.requirements, drive.criteria_cgpa = desc, reqs, cgpa
        drive.criteria_branch, drive.package, drive.status = branches, package, 'Open'
        drive.deadline = deadline + datetime.timedelta(days=days)
        drive.embedding = None
    db.session.commit()
    click.echo(f'Demo data ready. Logins (password "{DEMO_PASSWORD}"): hr@democorp.com, '
               'asha@student.com, ravi@student.com')


@click.command('system-check')
@with_appcontext
def system_check():
    """Print a summary of users, drives and applications."""
    admin = User.query.filter(User.roles.any(name='admin')).first()
    rows = [
        ('Database', current_app.config['SQLALCHEMY_DATABASE_URI']),
        ('Admin user', admin.email if admin else 'MISSING'),
        ('Users', User.query.count()),
        ('Students', StudentProfile.query.count()),
        ('Companies (approved)', CompanyProfile.query.filter_by(status='Approved').count()),
        ('Open drives', PlacementDrive.query.filter_by(status='Open').count()),
        ('Applications', Application.query.count()),
        ('Students with resumes', StudentProfile.query.filter(StudentProfile.resume_text.isnot(None)).count()),
    ]
    width = max(len(name) for name, _ in rows)
    for name, value in rows:
        click.echo(f'{name.ljust(width)}  {value}')


def register_commands(app):
    for command in (create_admin, reset_password, seed_demo, system_check):
        app.cli.add_command(command)
