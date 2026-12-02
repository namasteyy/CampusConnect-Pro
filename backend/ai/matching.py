# Scores how well a student fits a placement drive.
#
# score (0-100) = 60% semantic similarity (resume vs. job text embeddings)
#               + 40% skill coverage    (share of the drive's skills found in the resume)
# If the drive mentions no known skills, the score is purely semantic.
from . import embeddings
from .skills import extract_skills

SEMANTIC_WEIGHT = 0.6
SKILL_WEIGHT = 0.4


# ---------- Text that represents each side ----------

def student_text(student):
    parts = [student.resume_text or '']
    if student.department:
        parts.append(f'{student.department} student')
    if student.degree:
        parts.append(student.degree)
    return '\n'.join(p for p in parts if p)


def drive_text(drive):
    industry = drive.company.industry if drive.company else ''
    # Title is repeated so it weighs a bit more than boilerplate in the description
    return '\n'.join(p for p in [drive.title, drive.title, drive.description,
                                 drive.requirements, industry] if p)


def student_skills(student):
    return [s for s in (student.skills or '').split(',') if s]


def drive_skills(drive):
    return extract_skills(' '.join(p for p in [drive.title, drive.description, drive.requirements] if p))


# ---------- Cached vectors (stored on the row; recomputed if missing or stale) ----------

def get_student_vector(student):
    vec = embeddings.deserialize(student.embedding)
    if vec is None and student.resume_text:
        vec = embeddings.embed(student_text(student))
        student.embedding = embeddings.serialize(vec)  # caller commits
    return vec


def get_drive_vector(drive):
    vec = embeddings.deserialize(drive.embedding)
    if vec is None:
        vec = embeddings.embed(drive_text(drive))
        drive.embedding = embeddings.serialize(vec)  # caller commits
    return vec


def index_student(student):
    """(Re)build a student's skills + embedding from their resume text."""
    student.skills = ','.join(extract_skills(student.resume_text or ''))
    student.embedding = None
    get_student_vector(student)


def index_drive(drive):
    drive.embedding = None
    get_drive_vector(drive)


# ---------- Scoring ----------

def _label(score):
    if score >= 75:
        return 'Strong match'
    if score >= 55:
        return 'Good match'
    if score >= 35:
        return 'Fair match'
    return 'Low match'


def match(student, drive):
    """Return match details, or None if the student has no resume to compare."""
    s_vec = get_student_vector(student)
    if s_vec is None:
        return None
    d_vec = get_drive_vector(drive)

    raw = embeddings.cosine(s_vec, d_vec)
    lo, hi = embeddings.similarity_range()
    semantic = min(1.0, max(0.0, (raw - lo) / (hi - lo)))

    wanted = drive_skills(drive)
    have = set(student_skills(student))
    matched = [s for s in wanted if s in have]
    missing = [s for s in wanted if s not in have]

    if wanted:
        coverage = len(matched) / len(wanted)
        combined = SEMANTIC_WEIGHT * semantic + SKILL_WEIGHT * coverage
    else:
        coverage = None
        combined = semantic

    score = round(combined * 100)
    return {
        'score': score,
        'label': _label(score),
        'semantic_similarity': round(semantic * 100),
        'skill_coverage': round(coverage * 100) if coverage is not None else None,
        'matched_skills': matched,
        'missing_skills': missing,
    }
