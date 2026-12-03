"""Tests for resume parsing, skill extraction, embeddings, matching and recommendations."""
import pytest

from backend.ai import embeddings
from backend.ai.resume_parser import allowed_file, extract_text
from backend.ai.skills import extract_skills

BACKEND_RESUME = ('Asha - Computer Science. Skills: Python, Flask, Django, PostgreSQL, Docker, Git. '
                  'Built REST APIs and microservices for a placement portal.')
ML_RESUME = ('Ravi - deep learning with PyTorch and TensorFlow, NLP, computer vision with OpenCV, '
             'Python, Pandas, NumPy, scikit-learn.')


# ---------------- Unit tests ----------------

def test_extract_skills_handles_aliases_and_symbols():
    skills = extract_skills('Experienced in C++, node.js, ReactJS, k8s and CI/CD with Jenkins')
    assert {'C++', 'Node.js', 'React', 'Kubernetes', 'CI/CD'} <= set(skills)


def test_extract_skills_avoids_common_word_false_positives():
    assert extract_skills('I spent the rest of spring on a node in the graph') == []


def test_embeddings_are_normalised_and_deterministic(monkeypatch):
    vec = embeddings.embed('Python backend developer')
    assert vec == embeddings.embed('Python backend developer')
    assert abs(sum(v * v for v in vec) - 1.0) < 1e-6
    related = embeddings.cosine(vec, embeddings.embed('backend developer using Python and Flask'))
    unrelated = embeddings.cosine(vec, embeddings.embed('mechanical design with AutoCAD'))
    assert related > unrelated


def test_serialized_vectors_from_another_model_are_ignored():
    assert embeddings.deserialize('{"model": "some-other-model", "vector": [0.1]}') is None
    assert embeddings.deserialize(embeddings.serialize([0.6, 0.8])) == [0.6, 0.8]


def test_resume_parser():
    assert allowed_file('cv.pdf') and allowed_file('CV.TXT') and not allowed_file('cv.docx')
    assert extract_text(b'Hello   world\n\n\nPython', 'cv.txt') == 'Hello world\nPython'
    with pytest.raises(ValueError):
        extract_text(b'not a pdf', 'cv.pdf')


# ---------------- API tests ----------------

def test_resume_upload_detects_skills(api):
    student = api.register_student('s@x.com')
    res = api.upload_resume(student, BACKEND_RESUME)
    assert res.status_code == 200
    assert {'Python', 'Flask', 'Docker', 'SQL'} <= set(res.json['skills'])
    assert api.get('/api/student/profile', student).json['has_resume_file'] is True


def test_resume_upload_rejects_unsupported_files(api):
    student = api.register_student('s@x.com')
    assert api.upload_resume(student, 'x', filename='cv.docx').status_code == 400


def test_recommendations_rank_best_match_first(api):
    company = api.register_company('c@x.com')
    api.create_drive(company, title='Backend Developer', requirements='Python, Flask, Django, SQL, Docker, Git')
    api.create_drive(company, title='Machine Learning Engineer',
                     requirements='Python, PyTorch, TensorFlow, scikit-learn, NLP')
    api.create_drive(company, title='Design Engineer', requirements='AutoCAD', criteria_branch='Mechanical')

    backend_dev = api.register_student('a@x.com')
    api.upload_resume(backend_dev, BACKEND_RESUME)
    ml_dev = api.register_student('b@x.com')
    api.upload_resume(ml_dev, ML_RESUME)

    recs = api.get('/api/student/drives/recommended', backend_dev).json
    assert recs['has_resume'] is True
    titles = [d['title'] for d in recs['drives']]
    assert titles[0] == 'Backend Developer'
    assert 'Design Engineer' not in titles  # not eligible (branch)
    assert api.get('/api/student/drives/recommended', ml_dev).json['drives'][0]['title'] == 'Machine Learning Engineer'


def test_recommendations_without_resume_have_no_scores(api):
    company = api.register_company('c@x.com')
    api.create_drive(company)
    student = api.register_student('s@x.com')
    recs = api.get('/api/student/drives/recommended', student).json
    assert recs['has_resume'] is False
    assert recs['drives'][0]['match'] is None
    assert api.get(f'/api/student/drives/{recs["drives"][0]["id"]}/match', student).status_code == 404


def test_company_sees_applicants_ranked_with_resume_access(api):
    company = api.register_company('c@x.com')
    drive = api.create_drive(company, requirements='Python, Flask, Django, SQL, Docker')
    strong = api.register_student('a@x.com', name='Strong')
    api.upload_resume(strong, BACKEND_RESUME)
    none = api.register_student('b@x.com', name='NoResume', cgpa=9.5)
    for token in (none, strong):
        api.post(f'/api/student/apply/{drive}', token)

    applicants = api.get(f'/api/company/drive/{drive}/applications', company).json
    assert [a['student_name'] for a in applicants] == ['Strong', 'NoResume']
    assert applicants[0]['match']['score'] > 50 and applicants[1]['match'] is None
    assert api.get(f'/api/company/application/{applicants[0]["id"]}/resume', company).status_code == 200
    assert api.get(f'/api/company/application/{applicants[1]["id"]}/resume', company).status_code == 404

    other = api.register_company('c2@x.com', name='Other')
    assert api.get(f'/api/company/application/{applicants[0]["id"]}/resume', other).status_code == 403
