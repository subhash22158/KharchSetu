"""Shared helpers for the accounts app: normalisation, image validation,
OTP generation/hashing and a small cache-based failed-attempt limiter."""
import hashlib
import hmac
import logging
import re
import secrets

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError

logger = logging.getLogger("accounts")

MAX_PHOTO_BYTES = 3 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}


def normalize_email(value):
    return (value or "").strip().lower()


def normalize_mobile(value):
    """Digits only; drops a leading 0 or the 91 country code so that
    +91 98765 43210, 098765 43210 and 9876543210 compare equal."""
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def validate_profile_image(upload):
    """Validate size and *actual* image content (not just the client's content-type)."""
    from PIL import Image

    if upload.size > MAX_PHOTO_BYTES:
        raise ValidationError("Profile photo must be smaller than 3 MB.")
    try:
        upload.seek(0)
        img = Image.open(upload)
        fmt = img.format
        img.verify()
    except Exception:
        raise ValidationError("Upload a valid JPG, PNG or WEBP image.")
    finally:
        upload.seek(0)
    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("Only JPG, PNG or WEBP images are allowed.")
    return upload


# ---------------------------------------------------------------- OTP helpers
def generate_otp():
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp, salt):
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{salt}:{otp}".encode(), hashlib.sha256).hexdigest()


def otp_matches(entered, otp_hash, salt):
    return hmac.compare_digest(hash_otp((entered or "").strip(), salt), otp_hash)


# --------------------------------------------------------- failed-attempt limit
LOGIN_MAX_FAILURES = getattr(settings, "LOGIN_MAX_FAILURES", 5)
LOGIN_LOCK_SECONDS = getattr(settings, "LOGIN_LOCK_SECONDS", 15 * 60)


def client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def _lock_key(request, identifier):
    raw = f"{client_ip(request)}|{(identifier or '').strip().lower()}"
    return "login-fail:" + hashlib.sha256(raw.encode()).hexdigest()


def is_locked(request, identifier):
    return cache.get(_lock_key(request, identifier), 0) >= LOGIN_MAX_FAILURES


def register_failure(request, identifier):
    key = _lock_key(request, identifier)
    try:
        cache.add(key, 0, LOGIN_LOCK_SECONDS)
        cache.incr(key)
    except ValueError:  # key expired between add and incr
        cache.set(key, 1, LOGIN_LOCK_SECONDS)


def clear_failures(request, identifier):
    cache.delete(_lock_key(request, identifier))
