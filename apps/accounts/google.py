from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

User = get_user_model()


class GoogleAuthError(Exception):
    pass


def verify_id_token(token):
    if not settings.GOOGLE_CLIENT_IDS:
        raise GoogleAuthError("Google login is not configured (set GOOGLE_CLIENT_ID).")
    try:
        # audience=None here; we check it ourselves so several client IDs (web, Android, iOS) can be allowed
        claims = google_id_token.verify_oauth2_token(token, google_requests.Request(), audience=None)
    except ValueError as e:
        raise GoogleAuthError("Invalid Google token.") from e
    if claims.get("aud") not in settings.GOOGLE_CLIENT_IDS:
        raise GoogleAuthError("Google token was issued for a different app.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise GoogleAuthError("Your Google account email is not verified.")
    return claims


@transaction.atomic
def get_or_create_user(claims):
    google_id, email = claims["sub"], claims["email"].lower()
    user = User.objects.filter(google_id=google_id).first()
    created = False
    if not user:
        user = User.objects.select_for_update().filter(email__iexact=email).first()
        if user:
            user.google_id = google_id  # Google proved they own this email
            user.save(update_fields=["google_id"])
        else:
            user = User.objects.create_user(email, password=None, full_name=claims.get("name", "")[:150], google_id=google_id)
            created = True
    if not user.is_active:
        raise GoogleAuthError("This account is disabled.")
    if not user.is_email_verified:
        user.mark_email_verified()
    return user, created
