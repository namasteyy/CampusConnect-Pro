# These are the API routes for Student actions
from flask import Blueprint, jsonify, request, send_file, current_app
from werkzeug.utils import secure_filename
from flask_security import roles_required, current_user
from ..extensions import db, cache
from ..models import StudentProfile, PlacementDrive, CompanyProfile, Application, SystemJobLog
from ..eligibility import eligibility_issue, is_open_for_applications
import os
import glob

# Create a blueprint for student-related tasks
student_bp = Blueprint('student', __name__)


# Cached student pages include a "data version" in their cache key. Bumping the version
# (after an application, a profile change or a drive change) makes every old entry stale.
# (cache.delete_memoized() does nothing for @cache.cached views, so it can't be used here.)
def student_cache_version():
    return cache.get('student_data_version') or 0


def bump_student_cache():
    cache.set('student_data_version', student_cache_version() + 1, timeout=0)

# This route lets students view and update their profile
@student_bp.route('/profile', methods=['GET', 'POST'])
@roles_required('student') # Only students can access this
def profile():
    # My profile data
    my_profile = current_user.student_profile
    
    if request.method == 'POST':
        # Get data from frontend
        data = request.get_json()
        
        # CGPA arrives as a string from the form; store it as a real number
        try:
            new_cgpa = float(data.get('cgpa', my_profile.cgpa))
        except (TypeError, ValueError):
            return jsonify({'message': 'CGPA must be a number'}), 400
        if not 0 <= new_cgpa <= 10:
            return jsonify({'message': 'CGPA must be between 0 and 10'}), 400

        # Update each field one by one
        my_profile.name = data.get('name', my_profile.name)
        my_profile.cgpa = new_cgpa
        my_profile.degree = data.get('degree', my_profile.degree)
        my_profile.department = data.get('department', my_profile.department)
        my_profile.resume_link = data.get('resume_link', my_profile.resume_link)
        my_profile.report_format = data.get('report_format', my_profile.report_format)
        
        # Save changes to the SQLite database
        db.session.commit()
        bump_student_cache()  # eligibility may have changed
        return jsonify({'message': 'Profile updated successfully!'})
        
    # Send profile data back to Vue as JSON
    return jsonify({
        'name': my_profile.name,
        'cgpa': my_profile.cgpa,
        'degree': my_profile.degree,
        'department': my_profile.department,
        'resume_link': my_profile.resume_link,
        'report_format': my_profile.report_format,
        'has_resume_file': bool(my_profile.resume_filename),
        'skills': [x for x in (my_profile.skills or '').split(',') if x]
    })

# Helper function to create a unique cache key for each student
def make_student_cache_key():
    return f"open_drives_{student_cache_version()}_{current_user.id}_{request.args.get('q', '')}"

# Get all "Open" drives that the student is eligible for
@student_bp.route('/drives/open', methods=['GET'])
@roles_required('student')
@cache.cached(timeout=300, make_cache_key=make_student_cache_key)
def get_open_drives():
    student_obj = current_user.student_profile
    if not student_obj:
        return jsonify([])
        
    # Check if there is a search query in the URL
    search_query = request.args.get('q', '')
    
    # Filter drives by status and CGPA criteria
    query = PlacementDrive.query.filter(
        PlacementDrive.status == 'Open',
        PlacementDrive.criteria_cgpa <= student_obj.cgpa
    )
    
    # If student is searching for something specific
    if search_query:
        search_filter = f"%{search_query}%"
        query = query.join(CompanyProfile).filter(
            (PlacementDrive.title.ilike(search_filter)) | 
            (CompanyProfile.name.ilike(search_filter))
        )
    
    drives_list = query.all()
    final_output = []
    student_dept = student_obj.department.lower().strip()
    
    for d in drives_list:
        # Check branch criteria
        if d.criteria_branch:
            allowed_branches = [b.strip().lower() for b in d.criteria_branch.split(',')]
            if student_dept not in allowed_branches:
                continue

        # Add drive details to our result list
        final_output.append({
            'id': d.id,
            'company': d.company.name,
            'title': d.title,
            'description': d.description,
            'criteria_cgpa': d.criteria_cgpa,
            'deadline': d.deadline.isoformat(),
            'package': d.package
        })
    return jsonify(final_output)

# Apply for a specific placement drive
@student_bp.route('/apply/<int:drive_id>', methods=['POST'])
@roles_required('student')
def apply_drive(drive_id):
    drive_obj = PlacementDrive.query.get_or_404(drive_id)
    student_obj = current_user.student_profile
    
    # Check if student already placed
    if student_obj.status == 'Placed':
        return jsonify({'message': 'You are already placed!'}), 400

    # The drive must be open and before its deadline
    if not is_open_for_applications(drive_obj):
        return jsonify({'message': 'This drive is not accepting applications'}), 400

    # CGPA, branch, degree and year checks
    issue = eligibility_issue(student_obj, drive_obj)
    if issue:
        return jsonify({'message': issue}), 400

    # Check if student already applied to this drive
    old_app = Application.query.filter_by(drive_id=drive_obj.id, student_id=student_obj.id).first()
    if old_app:
        return jsonify({'message': 'Already applied!'}), 400
        
    # Save the application
    new_app = Application(drive_id=drive_obj.id, student_id=student_obj.id)
    db.session.add(new_app)
    db.session.commit()
    
    # Clear cache so list updates on frontend
    bump_student_cache()
    
    return jsonify({'message': 'Applied successfully!'}), 201

# Get list of all approved companies
# Eligibility differs per student, so each student gets their own cache entry
def make_companies_cache_key():
    return f"companies_{student_cache_version()}_{current_user.id}"

@student_bp.route('/companies', methods=['GET'])
@roles_required('student')
@cache.cached(timeout=600, make_cache_key=make_companies_cache_key) # 10 minute cache
def get_companies():
    comp_list = CompanyProfile.query.filter_by(status='Approved').all()
    
    final_results = []
    for c in comp_list:
        # Check if company has at least one drive student can join
        can_apply = any(is_open_for_applications(d) and not eligibility_issue(current_user.student_profile, d)
                        for d in c.drives)
        
        final_results.append({
            'id': c.id,
            'name': c.name,
            'website': c.website,
            'industry': c.industry,
            'has_eligible_drives': can_apply
        })
    return jsonify(final_results)

# Details of a company and its drives
@student_bp.route('/companies/<int:company_id>', methods=['GET'])
@roles_required('student')
def get_company_details(company_id):
    c = CompanyProfile.query.get_or_404(company_id)
    all_drives = PlacementDrive.query.filter_by(company_id=c.id, status='Open').all()
    
    d_list = []
    for d in all_drives:
        # Eligible = meets the criteria and the deadline hasn't passed
        eligible = is_open_for_applications(d) and not eligibility_issue(current_user.student_profile, d)
                
        d_list.append({
            'id': d.id,
            'title': d.title,
            'deadline': d.deadline.isoformat(),
            'description': d.description,
            'requirements': d.requirements,
            'package': d.package,
            'is_eligible': eligible
        })
        
    return jsonify({
        'id': c.id,
        'name': c.name,
        'description': c.description,
        'website': c.website,
        'drives': d_list
    })

# Show applications made by me
@student_bp.route('/my-applications', methods=['GET'])
@roles_required('student')
def my_applications():
    user_apps = Application.query.filter_by(student_id=current_user.student_profile.id).all()
    results = []
    for a in user_apps:
        results.append({
            'id': a.id,
            'drive_title': a.drive.title,
            'company': a.drive.company.name,
            'status': a.status,
            'date': a.date_applied.isoformat()
        })
    return jsonify(results)

# Let students trigger the CSV export batch job
@student_bp.route('/export/csv', methods=['POST'])
@roles_required('student')
def export_csv():
    from ..tasks import export_drives_csv
    student_id = current_user.student_profile.id
    # Trigger background job asynchronously
    export_drives_csv.delay(student_id)
    return jsonify({'message': 'Export work started!', 'student_id': student_id})

# Download the student's latest exported CSV file
@student_bp.route('/export/download', methods=['GET'])
@roles_required('student')
def download_csv():
    student_id = current_user.student_profile.id
    # Find the most recent CSV file for this student
    pattern = os.path.join(current_app.config['EXPORT_FOLDER'], f'my_export_{student_id}_*.csv')
    files = glob.glob(pattern)
    if not files:
        return jsonify({'message': 'No export found. Please trigger an export first.'}), 404
    # Sort by modification time, get the newest
    latest_file = max(files, key=os.path.getmtime)
    filename = os.path.basename(latest_file)
    return send_file(
        latest_file,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )


# ------------------------------------------------------------------
# AI features: resume upload + smart drive recommendations
# ------------------------------------------------------------------

def resume_folder():
    folder = current_app.config['RESUME_UPLOAD_FOLDER']
    os.makedirs(folder, exist_ok=True)
    return folder


# Upload a resume (PDF/TXT). We extract its text, detect skills and build an embedding.
@student_bp.route('/resume', methods=['POST'])
@roles_required('student')
def upload_resume():
    from ..ai.resume_parser import allowed_file, extract_text
    from ..ai.matching import index_student

    student_obj = current_user.student_profile
    uploaded = request.files.get('resume')
    if not uploaded or not uploaded.filename:
        return jsonify({'message': 'Please choose a resume file'}), 400
    if not allowed_file(uploaded.filename):
        return jsonify({'message': 'Only PDF or TXT resumes are allowed'}), 400

    file_bytes = uploaded.read()
    try:
        text = extract_text(file_bytes, uploaded.filename)
    except ValueError as err:
        return jsonify({'message': str(err)}), 400

    # Save the file as student_<id>.<ext> (replacing any older upload)
    ext = uploaded.filename.rsplit('.', 1)[1].lower()
    folder = resume_folder()
    for old in glob.glob(os.path.join(folder, f'student_{student_obj.id}.*')):
        os.remove(old)
    stored_name = secure_filename(f'student_{student_obj.id}.{ext}')
    with open(os.path.join(folder, stored_name), 'wb') as f:
        f.write(file_bytes)

    student_obj.resume_filename = stored_name
    student_obj.resume_text = text
    index_student(student_obj)  # skills + embedding
    db.session.commit()

    return jsonify({
        'message': 'Resume uploaded and analysed!',
        'skills': [x for x in (student_obj.skills or '').split(',') if x],
        'characters_extracted': len(text)
    })


# Download my own uploaded resume
@student_bp.route('/resume', methods=['GET'])
@roles_required('student')
def download_my_resume():
    student_obj = current_user.student_profile
    if not student_obj.resume_filename:
        return jsonify({'message': 'No resume uploaded yet'}), 404
    path = os.path.join(resume_folder(), student_obj.resume_filename)
    if not os.path.exists(path):
        return jsonify({'message': 'Resume file is missing, please upload again'}), 404
    return send_file(path, as_attachment=False, download_name=student_obj.resume_filename)


# Open drives the student is eligible for and hasn't applied to, ranked by AI match score
@student_bp.route('/drives/recommended', methods=['GET'])
@roles_required('student')
def recommended_drives():
    from ..ai.matching import match

    student_obj = current_user.student_profile
    limit = request.args.get('limit', 10, type=int)
    applied_ids = {a.drive_id for a in student_obj.applications}

    results = []
    for d in PlacementDrive.query.filter_by(status='Open').all():
        if d.id in applied_ids or not is_open_for_applications(d) or eligibility_issue(student_obj, d):
            continue
        results.append({
            'id': d.id,
            'company_id': d.company_id,
            'company': d.company.name,
            'title': d.title,
            'description': d.description,
            'requirements': d.requirements,
            'package': d.package,
            'deadline': d.deadline.isoformat(),
            'is_eligible': True,
            'match': match(student_obj, d)
        })
    db.session.commit()  # save any embeddings computed on the fly

    has_resume = bool(student_obj.resume_text)
    if has_resume:
        results.sort(key=lambda r: r['match']['score'], reverse=True)
    else:
        results.sort(key=lambda r: r['deadline'])  # no resume: soonest deadline first

    return jsonify({'has_resume': has_resume, 'drives': results[:limit]})


# Match details (score, matched / missing skills) for one drive
@student_bp.route('/drives/<int:drive_id>/match', methods=['GET'])
@roles_required('student')
def drive_match(drive_id):
    from ..ai.matching import match

    drive_obj = PlacementDrive.query.get_or_404(drive_id)
    result = match(current_user.student_profile, drive_obj)
    db.session.commit()
    if result is None:
        return jsonify({'message': 'Upload your resume to see your match score'}), 404
    return jsonify(result)


# Notifications for the logged-in student (their own CSV export jobs)
@student_bp.route('/notifications', methods=['GET'])
@roles_required('student')
def notifications():
    student_obj = current_user.student_profile
    logs = (SystemJobLog.query
            .filter(SystemJobLog.job_name == 'Export CSV',
                    SystemJobLog.message.contains(f'(student #{student_obj.id})'))
            .order_by(SystemJobLog.timestamp.desc()).limit(10).all())
    return jsonify([{
        'id': l.id,
        'job_name': l.job_name,
        'status': l.status,
        'message': l.message,
        'timestamp': l.timestamp.isoformat()
    } for l in logs])
