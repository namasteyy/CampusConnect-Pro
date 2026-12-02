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

Embeddings use `sentence-transformers` (all-MiniLM-L6-v2) if installed (`pip install sentence-transformers`), otherwise a built-in lightweight model that works offline with no extra setup. Force one with `AI_EMBEDDING_BACKEND=hashing` or `AI_EMBEDDING_BACKEND=sentence-transformers`. Existing databases get the new columns added automatically on startup.

## How to Run:

### 1. Setup Backend
1. Go to the `backend` folder.
2. Install dependencies: `pip install -r requirements.txt`
3. Run the app: `python app.py`
4. In another terminal, start Redis and run Celery:
   `celery -A celery_worker.celery worker --loglevel=info`
   `celery -A celery_worker.celery beat --loglevel=info`

### 2. Setup Frontend
1. Go to the `frontend` folder.
2. Install packages: `npm install`
3. Run dev server: `npm run dev`

### 3. Login Details
- **Admin:** admin@institute.com / admin
- **Student/Company:** You can register from the signup page.

Hope you like my project!
