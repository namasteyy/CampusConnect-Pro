# API for the AI placement assistant (RAG chatbot)
import time
from collections import defaultdict, deque

from flask import Blueprint, jsonify, request, current_app
from flask_security import roles_required, current_user

from ..extensions import db

chat_bp = Blueprint('chat', __name__)

MAX_QUESTION_CHARS = 1000
MAX_HISTORY_MESSAGES = 10
MAX_HISTORY_CHARS = 4000

# Simple in-memory rate limit per user (enough for a single-process college deployment)
_recent_requests = defaultdict(deque)


def _rate_limited(user_id):
    limit = current_app.config['CHAT_RATE_LIMIT']
    window = current_app.config['CHAT_RATE_WINDOW_SECONDS']
    now = time.time()
    q = _recent_requests[user_id]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def _clean_history(raw):
    """Keep only well-formed, alternating user/assistant text turns, starting with 'user'."""
    if not isinstance(raw, list):
        return []
    turns = []
    for item in raw[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(item, dict):
            continue
        role, content = item.get('role'), item.get('content')
        if role not in ('user', 'assistant') or not isinstance(content, str) or not content.strip():
            continue
        if turns and turns[-1]['role'] == role:
            continue  # drop out-of-order turns
        turns.append({'role': role, 'content': content.strip()[:MAX_HISTORY_CHARS]})
    while turns and turns[0]['role'] != 'user':
        turns.pop(0)
    if turns and turns[-1]['role'] == 'user':
        turns.pop()  # the new question is added as the final user turn
    return turns


@chat_bp.route('/ask', methods=['POST'])
@roles_required('student')
def ask():
    from ..ai.assistant import answer, AssistantUnavailable

    data = request.get_json(silent=True) or {}
    question = (data.get('message') or '').strip()
    if not question:
        return jsonify({'message': 'Please type a question'}), 400
    if len(question) > MAX_QUESTION_CHARS:
        return jsonify({'message': f'Questions can be at most {MAX_QUESTION_CHARS} characters'}), 400
    if _rate_limited(current_user.id):
        return jsonify({'message': 'Too many questions, please wait a few minutes'}), 429

    student = current_user.student_profile
    try:
        result = answer(student, question, _clean_history(data.get('history')))
    except AssistantUnavailable as err:
        return jsonify({'message': str(err)}), err.status
    finally:
        db.session.commit()  # keep any embeddings computed while building context
    return jsonify(result)
