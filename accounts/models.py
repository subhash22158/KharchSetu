from django.db import models
from django.contrib.auth.models import User


class UserProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    full_name = models.CharField(
        max_length=100
    )

    age = models.PositiveIntegerField()

    mobile = models.CharField(
        max_length=15
    )

    mobile_verified = models.BooleanField(
        default=False
    )

    email_verified = models.BooleanField(
        default=False
    )

    profile_photo = models.ImageField(
        upload_to="profile_photos/",
        blank=True,
        null=True
    )

    # System-generated unique ID (e.g. KS000042) that can be used to log in.
    user_code = models.CharField(
        max_length=12,
        unique=True,
        null=True,
        blank=True,
        editable=False
    )

    # Digits-only mobile used for uniqueness checks (NULL when empty/duplicate legacy data).
    mobile_normalized = models.CharField(
        max_length=15,
        unique=True,
        null=True,
        blank=True,
        editable=False
    )

    def save(self, *args, **kwargs):
        from .utils import normalize_mobile
        if not self.user_code and self.user_id:
            self.user_code = f"KS{self.user_id:06d}"
        self.mobile_normalized = normalize_mobile(self.mobile) or None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.user.username


class LoginOTP(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    otp = models.CharField(
        max_length=6
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    is_verified = models.BooleanField(
        default=False
    )

    def __str__(self):
        return self.user.username


class PasswordResetOTP(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    otp = models.CharField(
        max_length=6
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    is_verified = models.BooleanField(
        default=False
    )

    def __str__(self):
        return self.user.username