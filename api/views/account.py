from django.conf import settings
from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import CreateAPIView, GenericAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.email import send_password_reset_email, send_verification_email

from ..permissions import AuthThrottleMixin
from ..serializers.account import (
    ChangePasswordSerializer,
    ChangePlanSerializer,
    EmailAddressSerializer,
    GoogleLoginSerializer,
    GoogleTokenPairSerializer,
    LoginSerializer,
    LogoutSerializer,
    PlanInfoSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    TokenPairSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)
from ..serializers.common import MessageSerializer

User = get_user_model()


class RegisterAPIView(AuthThrottleMixin, CreateAPIView):
    serializer_class = RegisterSerializer

    @extend_schema(responses={201: UserSerializer})
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if settings.REQUIRE_EMAIL_VERIFICATION:
            send_verification_email(user)
        else:
            user.mark_email_verified()
        return Response(
            {
                "user": UserSerializer(user).data,
                "detail": "Account created. Check your email to verify your address."
                if settings.REQUIRE_EMAIL_VERIFICATION
                else "Account created.",
            },
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(AuthThrottleMixin, GenericAPIView):
    serializer_class = LoginSerializer

    @extend_schema(responses=TokenPairSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(TokenPairSerializer.for_user(serializer.validated_data["user"]))


class GoogleLoginAPIView(AuthThrottleMixin, GenericAPIView):
    serializer_class = GoogleLoginSerializer

    @extend_schema(responses=GoogleTokenPairSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = TokenPairSerializer.for_user(serializer.validated_data["user"])
        data["created"] = serializer.validated_data["created"]
        return Response(data, status=status.HTTP_201_CREATED if data["created"] else status.HTTP_200_OK)


class LogoutAPIView(GenericAPIView):
    serializer_class = LogoutSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MessageSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Logged out."})


class RefreshTokenAPIView(TokenRefreshView):
    pass


class VerifyEmailAPIView(AuthThrottleMixin, GenericAPIView):
    serializer_class = VerifyEmailSerializer

    @extend_schema(responses=TokenPairSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.mark_email_verified()
        return Response(TokenPairSerializer.for_user(user))


class ResendVerificationAPIView(AuthThrottleMixin, GenericAPIView):
    serializer_class = EmailAddressSerializer

    @extend_schema(responses=MessageSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data["email"], is_email_verified=False).first()
        if user:
            send_verification_email(user)
        return Response({"detail": "If that account exists and is unverified, a new link has been sent."})


class ForgotPasswordAPIView(AuthThrottleMixin, GenericAPIView):
    serializer_class = EmailAddressSerializer

    @extend_schema(responses=MessageSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data["email"], is_active=True).first()
        if user:
            send_password_reset_email(user)
        return Response({"detail": "If that email is registered, a reset link has been sent."})


class ResetPasswordAPIView(AuthThrottleMixin, GenericAPIView):
    serializer_class = ResetPasswordSerializer

    @extend_schema(responses=MessageSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password has been reset. You can log in now."})


class ChangePasswordAPIView(GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MessageSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password changed."})


class MeAPIView(RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class PlanListAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PlanInfoSerializer(many=True))
    def get(self, request):
        plans = [{"key": k, **v} for k, v in settings.PLANS.items()]
        return Response(PlanInfoSerializer(plans, many=True).data)


class ChangePlanAPIView(GenericAPIView):
    serializer_class = ChangePlanSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = request.user.profile
        profile.plan = serializer.validated_data["plan"]
        profile.save(update_fields=["plan"])
        return Response(UserSerializer(request.user).data)
