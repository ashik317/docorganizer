import re
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import User

PASSWORD = "Str0ng-Passw0rd!"


def link_from_last_email():
    return re.search(r"https?://\S+", mail.outbox[-1].body).group(0)


def uid_token(link):
    return link.rstrip("/").split("/")[-2:]


class EmailLinkTests(APITestCase):
    @override_settings(FRONTEND_URL="https://app.example.com")
    def test_verification_link_points_to_frontend(self):
        self.client.post(
            reverse("api-register"),
            {"email": "f@x.com", "full_name": "F", "password": PASSWORD, "password_confirm": PASSWORD},
        )
        self.assertTrue(link_from_last_email().startswith("https://app.example.com/verify-email/"))

    def test_bad_verification_token(self):
        r = self.client.post(reverse("api-verify-email"), {"uid": "xx", "token": "bad-token"})
        self.assertEqual(r.status_code, 400)

    def test_forgot_password_unknown_email_same_response(self):
        r = self.client.post(reverse("api-forgot-password"), {"email": "nobody@x.com"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_plans_are_public(self):
        r = self.client.get(reverse("api-plan-list"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual({p["key"] for p in r.data}, {"free", "pro", "business"})


class ApiAuthFlowTests(APITestCase):
    def test_full_api_flow(self):
        # Register
        r = self.client.post(
            reverse("api-register"),
            {"email": "api@x.com", "full_name": "Api", "password": PASSWORD, "password_confirm": PASSWORD},
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(mail.outbox), 1)

        # Login blocked until verified
        r = self.client.post(reverse("api-login"), {"email": "api@x.com", "password": PASSWORD})
        self.assertEqual(r.status_code, 400)

        # Verify with uid + token from the email -> returns tokens
        uid, token = uid_token(link_from_last_email())
        r = self.client.post(reverse("api-verify-email"), {"uid": uid, "token": token})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("access", r.data)
        # second use fails
        self.assertEqual(self.client.post(reverse("api-verify-email"), {"uid": uid, "token": token}).status_code, 400)

        # Login
        r = self.client.post(reverse("api-login"), {"email": "API@x.com", "password": PASSWORD})
        self.assertEqual(r.status_code, 200)
        access, refresh = r.data["access"], r.data["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        # Me
        r = self.client.get(reverse("api-me"))
        self.assertEqual(r.data["email"], "api@x.com")
        self.assertEqual(r.data["profile"]["plan"], "free")
        r = self.client.patch(reverse("api-me"), {"full_name": "New Name"})
        self.assertEqual(r.data["full_name"], "New Name")

        # Refresh token
        r = self.client.post(reverse("api-token-refresh"), {"refresh": refresh})
        self.assertEqual(r.status_code, 200)
        refresh = r.data["refresh"]  # rotated

        # Change password
        new = "N3w-Passw0rd!x"
        r = self.client.post(
            reverse("api-change-password"), {"old_password": "wrong", "new_password": new, "new_password_confirm": new}
        )
        self.assertEqual(r.status_code, 400)
        r = self.client.post(
            reverse("api-change-password"), {"old_password": PASSWORD, "new_password": new, "new_password_confirm": new}
        )
        self.assertEqual(r.status_code, 200)

        # Logout blacklists refresh token
        r = self.client.post(reverse("api-logout"), {"refresh": refresh})
        self.assertEqual(r.status_code, 200)
        self.client.credentials()
        r = self.client.post(reverse("api-token-refresh"), {"refresh": refresh})
        self.assertEqual(r.status_code, 401)

    def test_forgot_and_reset_via_api(self):
        User.objects.create_user("r@x.com", PASSWORD, is_email_verified=True)
        r = self.client.post(reverse("api-forgot-password"), {"email": "r@x.com"})
        self.assertEqual(r.status_code, 200)
        uid, token = uid_token(link_from_last_email())
        new = "Res3t-Passw0rd!"
        r = self.client.post(
            reverse("api-reset-password"),
            {"uid": uid, "token": token, "new_password": new, "new_password_confirm": new},
        )
        self.assertEqual(r.status_code, 200, r.data)
        # token is single-use (password hash changed)
        r = self.client.post(
            reverse("api-reset-password"),
            {"uid": uid, "token": token, "new_password": new, "new_password_confirm": new},
        )
        self.assertEqual(r.status_code, 400)
        r = self.client.post(reverse("api-login"), {"email": "r@x.com", "password": new})
        self.assertEqual(r.status_code, 200)

    def test_resend_verification(self):
        User.objects.create_user("u@x.com", PASSWORD)
        r = self.client.post(reverse("api-resend-verification"), {"email": "u@x.com"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_duplicate_and_weak_password(self):
        User.objects.create_user("d@x.com", PASSWORD)
        r = self.client.post(
            reverse("api-register"), {"email": "D@x.com", "password": PASSWORD, "password_confirm": PASSWORD}
        )
        self.assertIn("email", r.data)
        r = self.client.post(
            reverse("api-register"), {"email": "w@x.com", "password": "123", "password_confirm": "123"}
        )
        self.assertEqual(r.status_code, 400)

    def test_protected_endpoints_need_auth(self):
        self.assertEqual(self.client.get(reverse("api-me")).status_code, 401)


@override_settings(GOOGLE_CLIENT_IDS=["web-client.apps.googleusercontent.com"])
class GoogleLoginTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset the auth rate limit between tests

    def claims(self, **extra):
        return {
            "sub": "google-123",
            "email": "G.User@gmail.com",
            "email_verified": True,
            "name": "Google User",
            "aud": "web-client.apps.googleusercontent.com",
            **extra,
        }

    def google_login(self, claims):
        with mock.patch("apps.accounts.google.google_id_token.verify_oauth2_token", return_value=claims):
            return self.client.post(reverse("api-google-login"), {"id_token": "fake"})

    def test_new_user_is_created_verified_and_gets_tokens(self):
        r = self.google_login(self.claims())
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["created"])
        self.assertIn("access", r.data)
        user = User.objects.get(email="g.user@gmail.com")
        self.assertTrue(user.is_email_verified)
        self.assertEqual(user.google_id, "google-123")
        self.assertEqual(user.full_name, "Google User")
        self.assertFalse(user.has_usable_password())
        # second login: same account
        r = self.google_login(self.claims())
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["created"])
        self.assertEqual(User.objects.count(), 1)

    def test_links_existing_email_account(self):
        User.objects.create_user("g.user@gmail.com", PASSWORD)  # registered but never verified
        r = self.google_login(self.claims())
        self.assertEqual(r.status_code, 200, r.data)
        user = User.objects.get()
        self.assertEqual(user.google_id, "google-123")
        self.assertTrue(user.is_email_verified)
        self.assertTrue(user.check_password(PASSWORD))  # password login still works

    def test_rejects_wrong_audience_and_unverified_email(self):
        self.assertEqual(self.google_login(self.claims(aud="someone-else")).status_code, 400)
        self.assertEqual(self.google_login(self.claims(email_verified=False)).status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_rejects_invalid_token(self):
        with mock.patch(
            "apps.accounts.google.google_id_token.verify_oauth2_token", side_effect=ValueError("bad signature")
        ):
            r = self.client.post(reverse("api-google-login"), {"id_token": "garbage"})
        self.assertEqual(r.status_code, 400)

    @override_settings(GOOGLE_CLIENT_IDS=[])
    def test_not_configured(self):
        r = self.client.post(reverse("api-google-login"), {"id_token": "x"})
        self.assertEqual(r.status_code, 400)
