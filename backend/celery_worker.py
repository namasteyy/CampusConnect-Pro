"""Celery entry point: `celery -A celery_worker.celery worker` (run from the backend folder)."""
import os
import sys

# Make the project root importable so `backend.*` resolves
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app import create_app  # noqa: E402
from backend.extensions import celery  # noqa: E402,F401  (exposed for `celery -A celery_worker.celery`)

# Tasks run inside an application context
app = create_app()
app.app_context().push()

from backend import tasks  # noqa: E402,F401  (registers the task functions with Celery)
