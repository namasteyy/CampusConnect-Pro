# CampusConnect Pro

[![CI](https://github.com/namasteyy/Placement-Portal-Application---V2/actions/workflows/ci.yml/badge.svg)](https://github.com/namasteyy/Placement-Portal-Application---V2/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Vue](https://img.shields.io/badge/vue-3-42b883)

**CampusConnect Pro** is a campus placement platform that connects **students**, **recruiting companies** and the
**placement office**. Companies post recruitment drives, students apply to the drives they
are eligible for, and admins oversee the whole process. AI features rank students against
job requirements and answer placement questions with a retrieval-augmented assistant.

## Features

**Students**
- Browse approved companies and open drives, with eligibility checked automatically (CGPA, branch, degree, batch).
- Upload a resume (PDF/TXT); skills are extracted automatically.
- **Recommended for You:** eligible drives ranked by an AI match score, with "skills you have / skills to learn".
- **Ask AI:** a placement assistant that answers questions using the portal's data and cites its sources.
- Track applications, export history as CSV, receive deadline reminders and monthly reports by email.

**Companies**
- Register (admin approval required), create and edit drives, open/close them.
- Review applicants ranked by resume match, with matched and missing skills, and view uploaded resumes.
- Select, waitlist or reject applicants; selected students are marked as placed.

**Placement admin**
- Approve or reject companies, block users, manage drives.
- Dashboard with placement statistics, search, and a background-job activity log.
- Scheduled jobs: daily deadline reminders and monthly reports (email, optional Google Chat webhook).

## Architecture

```mermaid
flowchart LR
    UI["Vue 3 SPA<br/>(Vite, Bootstrap)"] -->|REST + auth token| API["Flask API<br/>backend/"]
    API --> DB[(SQLite)]
    API --> Cache[(Redis cache)]
    API -->|enqueue| Broker[(Redis broker)]
    Broker --> Worker["Celery worker + beat<br/>reminders, reports, CSV export"]
    Worker --> DB
    Worker --> SMTP[SMTP / MailHog]
    API --> AI["AI module backend/ai/<br/>resume parsing, matching, RAG"]
    AI -->|answers| Claude[Anthropic Claude API]
```

| Layer | Technology |
|---|---|
| Frontend | Vue 3, Vue Router, Vite, Bootstrap 5 (Bootswatch Lux), Axios |
| Backend | Flask 3, Flask-SQLAlchemy, Flask-Security-Too (token auth, roles), Flask-Caching |
| Jobs | Celery 5 with Redis (broker, beat scheduler) |
| AI | pypdf, skill extraction, embeddings (sentence-transformers or built-in), Anthropic Claude |
| Quality | pytest, ruff, GitHub Actions |

### How the AI features work

- **Resume matching** (`backend/ai/matching.py`): `score = 60% semantic similarity + 40% skill coverage`.
  Similarity compares embeddings of the resume and the drive's title, description and requirements;
  skill coverage is the share of the drive's skills found in the resume. Embeddings use
  `sentence-transformers` (all-MiniLM-L6-v2) when installed, otherwise a dependency-free hashing
  model, and are cached in the database.
- **Placement assistant** (`backend/ai/assistant.py`): for each question it retrieves the most relevant
  chunks from the placement guide (`backend/ai/knowledge/*.md`), open drives and companies (hybrid
  embedding + keyword ranking), adds the student's profile, applications and per-drive eligibility,
  and asks Claude to answer using only that context with `[S1]`-style citations. Without an API key it
  falls back to returning the matching sources. Requests are validated and rate-limited per student.

## Getting started

### Prerequisites
- Python 3.11+
- Node.js 20.19+ (required by Vite 7)
- Redis (for Celery and caching). To run without Redis, set `CACHE_TYPE=SimpleCache`; background jobs then won't run.
- [MailHog](https://github.com/mailhog/MailHog) (optional, to see emails at http://localhost:8025)

### 1. Backend

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env          # optional: adjust settings
python -m backend.app         # API on http://localhost:5001
```

Optional demo data (company, two students, three drives; password `demo1234`):

```bash
flask --app backend.app seed-demo
```

### 2. Background jobs (separate terminals, from the `backend/` folder)

```bash
celery -A celery_worker.celery worker --loglevel=info
celery -A celery_worker.celery beat --loglevel=info
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

The default admin login is `admin@institute.com` / `admin` (change it with `DEFAULT_ADMIN_EMAIL` /
`DEFAULT_ADMIN_PASSWORD` before the first start, or with `flask --app backend.app reset-password`).

## Configuration

All settings are environment variables, loaded from `.env` in the project root. See
[`.env.example`](.env.example) for the full list. The important ones:

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY`, `SECURITY_PASSWORD_SALT` | development values | **Must be set in production.** Changing the salt invalidates existing passwords. |
| `DATABASE_URL` | `sqlite:///instance/ppa.db` | SQLAlchemy database URL |
| `REDIS_URL` | `redis://localhost:6379` | Celery broker and cache |
| `FRONTEND_URL` | `http://localhost:5173` | Origin allowed by CORS |
| `MAIL_SERVER`, `MAIL_PORT` | `127.0.0.1`, `1025` | SMTP server for notifications |
| `ANTHROPIC_API_KEY` | unset | Enables AI answers in the placement assistant |
| `CHAT_MODEL`, `CHAT_EFFORT`, `CHAT_RATE_LIMIT` | `claude-opus-5-5`, `low`, `20` | Assistant model, effort and per-student limit (per 10 min) |
| `AI_EMBEDDING_BACKEND` | `auto` | `auto`, `hashing` or `sentence-transformers` |

The frontend reads `VITE_API_URL` from `frontend/.env` (see `frontend/.env.example`).

Runtime data (database, uploaded resumes, CSV exports) lives in `instance/`, which is git-ignored.
Databases created by older versions get new columns added automatically on startup.

## Management commands

Run from the project root:

| Command | Description |
|---|---|
| `flask --app backend.app seed-demo` | Create demo company, students and drives (safe to re-run) |
| `flask --app backend.app create-admin` | Create an admin, or promote an existing user |
| `flask --app backend.app reset-password EMAIL` | Set a new password and re-activate the account |
| `flask --app backend.app system-check` | Summary of users, drives and applications |

## API overview

All endpoints are under `/api` and use the `Authentication-Token` header returned by login.

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/profile` |
| Student | `GET/POST /student/profile`, `POST/GET /student/resume`, `GET /student/companies`, `GET /student/companies/<id>`, `GET /student/drives/open`, `GET /student/drives/recommended`, `GET /student/drives/<id>/match`, `POST /student/apply/<drive_id>`, `GET /student/my-applications`, `POST /student/export/csv`, `GET /student/export/download`, `GET /student/notifications` |
| Company | `GET/POST /company/drives`, `GET/PUT /company/drives/<id>`, `POST /company/drives/<id>/status`, `GET /company/drive/<id>/applications`, `POST /company/application/<id>/status`, `GET /company/application/<id>/resume` |
| Admin | `GET /admin/stats`, `GET /admin/users`, `/admin/companies`, `/admin/students`, `/admin/drives`, `/admin/applications`, `GET /admin/search`, `POST /admin/users/<id>/block` and `/unblock`, `POST /admin/company/approve/<id>`, `POST /admin/company/status/<id>`, `POST /admin/drives/<id>/status`, `POST /admin/reports/generate`, `POST /admin/reminders/trigger`, `GET /admin/jobs/logs` |
| Assistant | `POST /chat/ask` with `{"message": "...", "history": [...]}` |
| Health | `GET /health` |

## Project structure

```
.
├── backend/
│   ├── app.py              # application factory
│   ├── config.py           # settings from environment variables
│   ├── commands.py         # flask CLI commands
│   ├── eligibility.py      # shared eligibility rules
│   ├── tasks.py            # Celery jobs: reminders, reports, CSV export
│   ├── celery_worker.py    # Celery entry point
│   ├── models/             # SQLAlchemy models
│   ├── routes/             # API blueprints: auth, student, company, admin, chat
│   ├── ai/                 # resume parsing, skills, embeddings, matching, RAG assistant
│   │   └── knowledge/      # placement guide used by the assistant
│   └── tests/              # pytest suite
├── frontend/
│   └── src/
│       ├── components/     # dashboards, login/register, chat assistant
│       ├── router/
│       └── config.js       # API base URL
├── .github/workflows/ci.yml
├── .env.example
└── pyproject.toml          # pytest, ruff and coverage settings
```

## Development

```bash
pip install -r backend/requirements-dev.txt
pytest                        # run the test suite
pytest --cov                  # with coverage
ruff check backend            # lint
```

The test suite uses an isolated SQLite database per test and never calls external services:
email is captured and the Claude API is replaced with a fake. CI runs lint and tests on Python
3.11–3.13 and builds the frontend on every push and pull request.
