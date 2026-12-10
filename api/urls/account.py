from django.urls import path

from ..views.account import (
    RegisterAPIView,
    VerifyEmailAPIView,
    ResendVerificationAPIView,
    LoginAPIView,
    GoogleLoginAPIView,
    LogoutAPIView,
    RefreshTokenAPIView,
    ForgotPasswordAPIView,
    ResetPasswordAPIView,
    ChangePasswordAPIView,
    MeAPIView,
    PlanListAPIView,
    ChangePlanAPIView,
)

urlpatterns = [
    # Register + email verification
    path("register/", RegisterAPIView.as_view(), name="api-register"),
    path("verify-email/", VerifyEmailAPIView.as_view(), name="api-verify-email"),
    path("verify-email/resend/", ResendVerificationAPIView.as_view(), name="api-resend-verification"),
    # Login / logout / tokens
    path("login/", LoginAPIView.as_view(), name="api-login"),
    path("google/", GoogleLoginAPIView.as_view(), name="api-google-login"),
    path("logout/", LogoutAPIView.as_view(), name="api-logout"),
    path("token/refresh/", RefreshTokenAPIView.as_view(), name="api-token-refresh"),
    # Passwords
    path("password/forgot/", ForgotPasswordAPIView.as_view(), name="api-forgot-password"),
    path("password/reset/", ResetPasswordAPIView.as_view(), name="api-reset-password"),
    path("password/change/", ChangePasswordAPIView.as_view(), name="api-change-password"),
    # Current user + plans
    path("me/", MeAPIView.as_view(), name="api-me"),
    path("plans/", PlanListAPIView.as_view(), name="api-plan-list"),
    path("me/plan/", ChangePlanAPIView.as_view(), name="api-change-plan"),
]
