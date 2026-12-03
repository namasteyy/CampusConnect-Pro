# Shared eligibility rules (used by applying, recommendations and the AI assistant)
import datetime


def eligibility_issue(student, drive):
    """Return why a student can't apply to a drive, or None if they can."""
    if student.cgpa is None or student.cgpa < (drive.criteria_cgpa or 0):
        return f'Required CGPA is {drive.criteria_cgpa}'
    if drive.criteria_branch:
        allowed = [b.strip().lower() for b in drive.criteria_branch.split(',') if b.strip()]
        if allowed and (student.department or '').lower().strip() not in allowed:
            return 'Your department is not eligible'
    if drive.criteria_degree and student.degree:
        if drive.criteria_degree.lower().strip() != student.degree.lower().strip():
            return f'Required degree: {drive.criteria_degree}'
    if drive.criteria_year and student.year:
        if drive.criteria_year != student.year:
            return f'Only for batch {drive.criteria_year}'
    return None


def is_open_for_applications(drive):
    # Deadlines are stored as dates (midnight), so the deadline day itself is still open
    return drive.status == 'Open' and (drive.deadline is None or drive.deadline.date() >= datetime.date.today())
