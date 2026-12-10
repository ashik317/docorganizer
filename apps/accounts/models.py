from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from apps.common.models import TimeStampedModel


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, is_email_verified=True)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    username = None
    email = models.EmailField("email address", unique=True)
    full_name = models.CharField(max_length=150, blank=True)
    is_email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    google_id = models.CharField(max_length=255, unique=True, null=True, blank=True)  # Google "sub"

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        db_table = "accounts_user"

    def __str__(self):
        return self.email

    @property
    def display_name(self):
        return self.full_name or self.email.split("@")[0]

    def mark_email_verified(self):
        self.is_email_verified = True
        self.email_verified_at = timezone.now()
        self.save(update_fields=["is_email_verified", "email_verified_at"])


class Profile(TimeStampedModel):
    PLAN_CHOICES = [(k, v["name"]) for k, v in settings.PLANS.items()]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES, default="free")
    runs_this_month = models.PositiveIntegerField(default=0)
    usage_period = models.CharField(max_length=7, default="")  # "2026-12"
    stripe_customer_id = models.CharField(max_length=100, blank=True)

    class Meta:
        db_table = "accounts_profile"

    def __str__(self):
        return f"{self.user} ({self.plan})"

    def _reset_if_new_month(self):
        period = timezone.now().strftime("%Y-%m")
        if self.usage_period != period:
            self.usage_period = period
            self.runs_this_month = 0
            self.save(update_fields=["usage_period", "runs_this_month"])

    @property
    def monthly_limit(self):
        return settings.PLANS[self.plan]["monthly_runs"]

    @property
    def runs_left(self):
        self._reset_if_new_month()
        return max(self.monthly_limit - self.runs_this_month, 0)

    def use_run(self):
        self._reset_if_new_month()
        Profile.objects.filter(pk=self.pk).update(runs_this_month=models.F("runs_this_month") + 1)
        self.refresh_from_db(fields=["runs_this_month"])


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
