# Placement Portal Project

This is my college project for the Placement Portal. It helps students find jobs and companies manage their recruitment drives.

## Tech Stack Used:
- **Backend:** Flask (Python)
- **Frontend:** Vue.js 3
- **Styling:** Bootstrap (Bootswatch Lux theme)
- **Database:** SQLite (ppa.db)
- **Background Tasks:** Celery with Redis

## AI Features (Resume Matching)
- **Resume upload:** students upload a PDF/TXT resume on their profile page. The text is extracted and skills (Python, SQL, React, ...) are detected automatically.
- **Recommended drives:** the student dashboard ranks eligible open drives by an AI match score and shows "skills you have" / "skills to learn".
- **Applicant ranking:** companies see each applicant's match score, matched/missing skills, and the uploaded resume, with the best matches first.

How the score works: `60% semantic similarity` (resume vs. job text embeddings) + `40% skill coverage` (share of the drive's required skills found in the resume). Code lives in `backend/ai/`.

- **AI placement assistant (RAG chatbot):** the "Ask AI" button on the student dashboard answers questions like "Which drives am I eligible for?" or "What does Waitlist mean?". For each question it retrieves the most relevant chunks from the placement guide (`backend/ai/knowledge/*.md`), open drives and companies, adds the student's own profile, applications and eligibility, and asks Claude to answer using only that context, citing sources as [S1], [S2]. Clicking a cited source opens that drive or company.

To turn on AI answers, set an Anthropic API key before starting the backend (without one, the assistant still shows the matching sources it found):
```
export ANTHROPIC_API_KEY=your-key-here
```
Optional settings: `CHAT_MODEL` (default `claude-opus-5-5`), `CHAT_EFFORT` (default `low`), `CHAT_RATE_LIMIT` (questions per student per 10 minutes, default 20). Edit `backend/ai/knowledge/placement_guide.md` to match your institute's real placement rules.

Embeddings use `sentence-transformers` (all-MiniLM-L6-v2) if installed (`pip install sentence-transformers`), otherwise a built-in lightweight model that works offline with no extra setup. Force one with `AI_EMBEDDING_BACKEND=hashing` or `AI_EMBEDDING_BACKEND=sentence-transformers`. Existing databases get the new columns added automatically on startup.

## How to Run:

### 1. Setup Backend
1. Install dependencies: `pip install -r backend/requirements.txt`
2. Run the app (from the project root): `python -m backend.app` (or `cd backend && python app.py`)
3. In another terminal, start Redis and run Celery from the `backend` folder:
   `celery -A celery_worker.celery worker --loglevel=info`
   `celery -A celery_worker.celery beat --loglevel=info`

The database, uploaded resumes and CSV exports are stored in the `instance/` folder at the project root.

### 2. Setup Frontend
1. Go to the `frontend` folder.
2. Install packages: `npm install`
3. Run dev server: `npm run dev`

### 3. Login Details
- **Admin:** admin@institute.com / admin
- **Student/Company:** You can register from the signup page.

Hope you like my project!
