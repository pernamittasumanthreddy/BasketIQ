"""Authentication, role-based access, and profile models."""

import secrets
from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """Custom BasketIQ user supporting Admin and Analyst roles."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        ANALYST = "analyst", "Retail Analyst"

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.ANALYST,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_analyst_role(self) -> bool:
        return self.role == self.Role.ANALYST

    @property
    def initials(self) -> str:
        first = (self.first_name or self.username[:1] or "B").upper()[:1]
        last = (self.last_name or "").upper()[:1]
        return f"{first}{last}" or first

    def __str__(self) -> str:
        return f"{self.username} ({self.get_role_display()})"


class UserProfile(models.Model):
    """Extended organizational profile for each BasketIQ user."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    job_title = models.CharField(max_length=100, blank=True, default="Merchandising Analyst")
    department = models.CharField(max_length=100, blank=True, default="Retail Analytics")
    phone = models.CharField(max_length=32, blank=True)
    preferred_store = models.ForeignKey(
        "core.Store",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="preferred_by_users",
    )
    bio = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Profile<{self.user.username}>"


class LocalPasswordResetToken(models.Model):
    """Local-only password reset token for development without external SMTP."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_tokens")
    token = models.CharField(max_length=96, unique=True, db_index=True)
    is_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def issue_for_user(cls, user: User, ttl_minutes: int = 45) -> "LocalPasswordResetToken":
        cls.objects.filter(user=user, is_used=False).update(is_used=True)
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(32),
            expires_at=timezone.now() + timedelta(minutes=ttl_minutes),
        )

    @property
    def is_valid(self) -> bool:
        return not self.is_used and self.expires_at > timezone.now()

    def __str__(self) -> str:
        return f"ResetToken<{self.user.username}>"
