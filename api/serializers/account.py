from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, password_validation
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import google
from apps.accounts.models import Profile
from apps.accounts.tokens import email_verification_token, password_reset_token, user_from_uid

User = get_user_model()


class EmailAddressSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ProfileSerializer(serializers.ModelSerializer):
    monthly_limit = serializers.IntegerField(read_only=True)
    runs_left = serializers.IntegerField(read_only=True)

    class Meta:
        model = Profile
        fields = ("plan", "runs_this_month", "monthly_limit", "runs_left")
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "is_email_verified", "date_joined", "profile")
        read_only_fields = ("id", "email", "is_email_verified", "date_joined", "profile")


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()

    @staticmethod
    def for_user(user):
        refresh = RefreshToken.for_user(user)
        return {"access": str(refresh.access_token), "refresh": str(refresh), "user": UserSerializer(user).data}


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("email", "full_name", "password", "password_confirm")

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        password_validation.validate_password(attrs["password"], User(email=attrs["email"]))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        user = authenticate(self.context.get("request"), email=attrs["email"].lower(), password=attrs["password"])
        if not user:
            raise serializers.ValidationError("Invalid email or password.", code="authorization")
        if settings.REQUIRE_EMAIL_VERIFICATION and not user.is_email_verified:
            raise serializers.ValidationError("Please verify your email before logging in.", code="unverified")
        attrs["user"] = user
        return attrs


class GoogleLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField()

    def validate(self, attrs):
        try:
            claims = google.verify_id_token(attrs["id_token"])
            attrs["user"], attrs["created"] = google.get_or_create_user(claims)
        except google.GoogleAuthError as e:
            raise serializers.ValidationError(str(e), code="google") from e
        return attrs


class GoogleTokenPairSerializer(TokenPairSerializer):
    created = serializers.BooleanField(help_text="True if this Google login created a new account")


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def save(self, **kwargs):
        try:
            RefreshToken(self.validated_data["refresh"]).blacklist()
        except TokenError as e:
            raise serializers.ValidationError({"refresh": str(e)}) from e


class UidTokenSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    token_generator = None

    def validate(self, attrs):
        user = user_from_uid(attrs["uid"])
        if not user or not self.token_generator.check_token(user, attrs["token"]):
            raise serializers.ValidationError("Invalid or expired link.")
        attrs["user"] = user
        return attrs


class VerifyEmailSerializer(UidTokenSerializer):
    token_generator = email_verification_token


class ResetPasswordSerializer(UidTokenSerializer):
    token_generator = password_reset_token
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password_confirm = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Passwords do not match."})
        password_validation.validate_password(attrs["new_password"], attrs["user"])
        return attrs

    def save(self, **kwargs):
        user = self.validated_data["user"]
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        if not user.is_email_verified:  # they proved they own the inbox
            user.mark_email_verified()
        return user


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password_confirm = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Passwords do not match."})
        password_validation.validate_password(attrs["new_password"], self.context["request"].user)
        return attrs

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        return user


class PlanInfoSerializer(serializers.Serializer):
    key = serializers.CharField()
    name = serializers.CharField()
    price = serializers.IntegerField()
    monthly_runs = serializers.IntegerField()


class ChangePlanSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=list(settings.PLANS.keys()))
