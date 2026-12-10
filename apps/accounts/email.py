from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils.html import escape

from .tokens import email_verification_token, encode_uid, password_reset_token


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=5)
def send_email_task(self, subject, to, text_body, html_body=None):
    msg = EmailMultiAlternatives(subject, text_body, settings.DEFAULT_FROM_EMAIL, [to])
    if html_body:
        msg.attach_alternative(html_body, "text/html")
    msg.send()
    return to


def send_email(to, subject, text_body, html_body=None):
    send_email_task.delay(subject=subject, to=to, text_body=text_body, html_body=html_body)


def _hours():
    return settings.PASSWORD_RESET_TIMEOUT // 3600


def _html(name, intro, button, link, note):
    name, link = escape(name), escape(link)
    return (
        '<div style="font-family:Arial,Helvetica,sans-serif;color:#1e293b;max-width:520px;margin:auto;padding:24px">'
        '<p style="font-size:20px;font-weight:bold;color:#4f46e5">DocOrganizer</p>'
        f"<p>Hi {name},</p><p>{intro}</p>"
        f'<p style="padding:12px 0"><a href="{link}" style="background:#4f46e5;color:#fff;padding:12px 22px;'
        f'border-radius:8px;text-decoration:none;font-weight:bold">{button}</a></p>'
        f'<p style="color:#64748b;font-size:13px">{note}</p>'
        f'<p style="color:#94a3b8;font-size:12px">If the button doesn\'t work, copy this link:<br>{link}</p></div>'
    )


def _frontend_link(path_template, uid, token):
    return settings.FRONTEND_URL + path_template.format(uid=uid, token=token)


def verification_link(user):
    return _frontend_link(
        settings.FRONTEND_VERIFY_EMAIL_PATH, encode_uid(user), email_verification_token.make_token(user)
    )


def reset_link(user):
    return _frontend_link(settings.FRONTEND_RESET_PASSWORD_PATH, encode_uid(user), password_reset_token.make_token(user))


def send_verification_email(user):
    link = verification_link(user)
    note = f"This link expires in {_hours()} hours. If you didn't create an account, ignore this email."
    send_email(
        subject="Verify your email — DocOrganizer",
        to=user.email,
        text_body=(
            f"Hi {user.display_name},\n\nThanks for signing up for DocOrganizer! "
            f"Confirm your email address here:\n\n{link}\n\n{note}\n"
        ),
        html_body=_html(
            user.display_name,
            "Thanks for signing up! Please confirm your email address to activate your account.",
            "Verify my email",
            link,
            note,
        ),
    )


def send_password_reset_email(user):
    link = reset_link(user)
    note = (
        f"This link expires in {_hours()} hours and works once. "
        "If you didn't ask for this, ignore this email — your password won't change."
    )
    send_email(
        subject="Reset your password — DocOrganizer",
        to=user.email,
        text_body=(
            f"Hi {user.display_name},\n\nWe received a request to reset your DocOrganizer password. "
            f"Choose a new one here:\n\n{link}\n\n{note}\n"
        ),
        html_body=_html(
            user.display_name, "We received a request to reset your password.", "Reset password", link, note
        ),
    )
