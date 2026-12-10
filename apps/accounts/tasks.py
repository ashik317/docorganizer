# Celery autodiscovers tasks.py; the email task itself lives in email.py.
from .email import send_email_task  # noqa: F401
