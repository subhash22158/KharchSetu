import hmac
import logging
import os
import random
import secrets
import time
import threading
import base64
import urllib.parse
import urllib.request
import urllib.error
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import SetPasswordForm
from django.core.mail import send_mail
from django.contrib import messages
from django.shortcuts import render, redirect
from django.db.models import Sum
from django.utils import timezone

from .forms import (
    SignupForm,
    ProfileSettingsForm,
    ChangePasswordForm
)

from .models import (
    UserProfile,
    LoginOTP,
    PasswordResetOTP
)
from .utils import (
    clear_failures,
    generate_otp,
    hash_otp,
    is_locked,
    normalize_email,
    normalize_mobile,
    otp_matches,
    register_failure,
)

logger = logging.getLogger("accounts")


# ============================================================
# EMAIL OTP DELIVERY (never logs the OTP, never fakes success)
# ============================================================

OTP_TTL_SECONDS = 10 * 60
OTP_RESEND_COOLDOWN = 60
OTP_MAX_ATTEMPTS = 5


def _send_email_otp(email, otp, name, purpose):
    """Send an OTP by email. Returns True only if the mail backend accepted it."""
    try:
        send_mail(
            subject=f"KharchSetu {purpose} OTP",
            message=(
                f"Hello {name},\n\n"
                f"Your KharchSetu {purpose.lower()} OTP is: {otp}\n\n"
                f"It is valid for {OTP_TTL_SECONDS // 60} minutes. Never share it with anyone.\n"
                "If you did not request this, please ignore this email.\n\n"
                "Regards,\nKharchSetu\nDeveloped by Subhash"
            ),
            from_email=None,
            recipient_list=[email],
            fail_silently=False,
        )
        return True
    except Exception:
        # The OTP is deliberately not part of this log line.
        logger.exception("Email OTP delivery failed (purpose=%s)", purpose)
        return False


def _mask_email(email):
    name, _, domain = email.partition("@")
    return (name[:2] + "***@" + domain) if domain else "your email"


# ============================================================
# SIGNUP  (details -> email OTP -> account created)
# ============================================================

def signup(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        form = SignupForm(request.POST, request.FILES)

        if form.is_valid():

            cd = form.cleaned_data
            otp = generate_otp()
            salt = secrets.token_hex(8)

            photo_path = ""
            photo = cd.get("profile_photo")
            if photo:
                ext = os.path.splitext(photo.name)[1].lower()
                if ext not in (".jpg", ".jpeg", ".png", ".webp"):
                    ext = ".jpg"
                photo_path = default_storage.save(
                    f"signup_tmp/{secrets.token_hex(12)}{ext}", photo
                )

            if not _send_email_otp(cd["email"], otp, cd["full_name"], "Registration"):
                if photo_path:
                    default_storage.delete(photo_path)
                form.add_error(
                    None,
                    "We could not send the verification email. Please check the email "
                    "address and try again, or contact the administrator if this continues."
                )
            else:
                request.session["pending_signup"] = {
                    "full_name": cd["full_name"],
                    "age": cd["age"],
                    "email": cd["email"],
                    "mobile": cd["mobile"],
                    "username": cd["username"],
                    "password_hash": make_password(cd["password"]),
                    "photo_path": photo_path,
                    "otp_hash": hash_otp(otp, salt),
                    "salt": salt,
                    "expires": time.time() + OTP_TTL_SECONDS,
                    "sent_at": time.time(),
                    "attempts": 0,
                }
                return redirect("verify_signup_otp")

    else:

        form = SignupForm()

    return render(request, "accounts/Signup.html", {"form": form})


def _clear_pending_signup(request):
    pending = request.session.pop("pending_signup", None)
    if pending and pending.get("photo_path"):
        default_storage.delete(pending["photo_path"])


def verify_signup_otp(request):

    pending = request.session.get("pending_signup")
    if not pending:
        return redirect("signup")

    ctx = {
        "heading": "Verify your email",
        "subtext": f"Enter the 6-digit code we sent to {_mask_email(pending['email'])}.",
        "action_url": "verify_signup_otp",
        "can_resend": True,
    }

    if request.method != "POST":
        return render(request, "accounts/verify_otp.html", ctx)

    # ---- resend ----
    if request.POST.get("action") == "resend":
        wait = OTP_RESEND_COOLDOWN - (time.time() - pending["sent_at"])
        if wait > 0:
            ctx["error"] = f"Please wait {int(wait) + 1} seconds before requesting another code."
            return render(request, "accounts/verify_otp.html", ctx)
        otp = generate_otp()
        salt = secrets.token_hex(8)
        if not _send_email_otp(pending["email"], otp, pending["full_name"], "Registration"):
            ctx["error"] = "We could not send the email right now. Please try again shortly."
            return render(request, "accounts/verify_otp.html", ctx)
        pending.update(otp_hash=hash_otp(otp, salt), salt=salt, sent_at=time.time(),
                       expires=time.time() + OTP_TTL_SECONDS, attempts=0)
        request.session["pending_signup"] = pending
        ctx["info"] = "A new code has been sent."
        return render(request, "accounts/verify_otp.html", ctx)

    # ---- verify ----
    if time.time() > pending["expires"]:
        _clear_pending_signup(request)
        messages.error(request, "The code has expired. Please register again.")
        return redirect("signup")

    if pending["attempts"] >= OTP_MAX_ATTEMPTS:
        _clear_pending_signup(request)
        messages.error(request, "Too many incorrect codes. Please register again.")
        return redirect("signup")

    if not otp_matches(request.POST.get("otp"), pending["otp_hash"], pending["salt"]):
        pending["attempts"] += 1
        request.session["pending_signup"] = pending
        left = OTP_MAX_ATTEMPTS - pending["attempts"]
        ctx["error"] = f"Incorrect code. {left} attempt(s) remaining."
        return render(request, "accounts/verify_otp.html", ctx)

    # Re-check uniqueness: someone may have registered while the OTP was pending.
    from .utils import normalize_mobile
    if (
        User.objects.filter(username__iexact=pending["username"]).exists()
        or User.objects.filter(email__iexact=pending["email"]).exists()
        or UserProfile.objects.filter(mobile_normalized=normalize_mobile(pending["mobile"])).exists()
    ):
        _clear_pending_signup(request)
        messages.error(request, "That username, email or mobile number was just registered. Please try again.")
        return redirect("signup")

    try:
        with transaction.atomic():
            user = User(username=pending["username"], email=pending["email"],
                        password=pending["password_hash"])
            user.save()
            profile = UserProfile(
                user=user,
                full_name=pending["full_name"],
                age=pending["age"],
                mobile=pending["mobile"],
                email_verified=True,
            )
            if pending.get("photo_path") and default_storage.exists(pending["photo_path"]):
                with default_storage.open(pending["photo_path"], "rb") as fh:
                    profile.profile_photo.save(
                        os.path.basename(pending["photo_path"]), ContentFile(fh.read()), save=False
                    )
            profile.save()
    except IntegrityError:
        _clear_pending_signup(request)
        messages.error(request, "That username, email or mobile number is already registered.")
        return redirect("signup")

    _clear_pending_signup(request)
    messages.success(request, f"Account created. Your User ID is {profile.user_code}. Please log in.")
    return redirect("login")


# ============================================================
# LOGIN  (username / user ID / email / mobile + password)
# ============================================================

def _candidate_users(identifier):
    ident = identifier.strip()
    query = (
        Q(username__iexact=ident)
        | Q(email__iexact=normalize_email(ident))
        | Q(userprofile__user_code__iexact=ident)
    )
    normalized = normalize_mobile(ident)
    if len(normalized) >= 10:
        query |= Q(userprofile__mobile_normalized=normalized)
    return list(User.objects.filter(query, is_active=True).distinct()[:5])


def _authenticate_identifier(request, identifier, password):
    """Authenticate against the *same* account the identifier points to.
    The password is always checked by Django's auth backend for that account."""
    for candidate in _candidate_users(identifier):
        user = authenticate(request, username=candidate.username, password=password)
        if user is not None and user.pk == candidate.pk:
            return user
    return None


def user_login(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        identifier = (request.POST.get("identifier") or request.POST.get("username") or "").strip()
        password = request.POST.get("password", "")

        if not identifier or not password:
            return render(request, "accounts/login.html", {"error": "Enter your login ID and password."})

        if is_locked(request, identifier):
            return render(request, "accounts/login.html", {
                "error": "Too many failed attempts. Please wait 15 minutes and try again."
            })

        user = _authenticate_identifier(request, identifier, password)

        if user is None:
            register_failure(request, identifier)
            return render(request, "accounts/login.html", {
                "error": "Incorrect login ID or password. Please try again."
            })

        clear_failures(request, identifier)

        # Optional: set LOGIN_OTP_REQUIRED = False in settings to skip the email OTP step.
        if not getattr(settings, "LOGIN_OTP_REQUIRED", True):
            login(request, user)
            return redirect("dashboard")

        if not user.email:
            return render(request, "accounts/login.html", {
                "error": "No email is registered for this account, so the login OTP cannot be sent."
            })

        otp = generate_otp()
        LoginOTP.objects.filter(user=user).delete()
        LoginOTP.objects.create(user=user, otp=otp)

        if not _send_email_otp(user.email, otp, user.username, "Login"):
            LoginOTP.objects.filter(user=user).delete()
            return render(request, "accounts/login.html", {
                "error": "We could not send the login OTP email. Please try again, or contact the administrator."
            })

        request.session["otp_user_id"] = user.id
        request.session["login_otp_attempts"] = 0
        request.session.set_expiry(10 * 60)

        return redirect("verify_login_otp")

    return render(request, "accounts/login.html")


# ============================================================
# VERIFY LOGIN OTP
# ============================================================

def verify_login_otp(request):

    user_id = request.session.get("otp_user_id")
    if not user_id:
        return redirect("login")

    user = User.objects.filter(id=user_id, is_active=True).first()
    if user is None:
        return redirect("login")

    ctx = {
        "heading": "Verify login",
        "subtext": f"Enter the 6-digit code we sent to {_mask_email(user.email)}.",
        "action_url": "verify_login_otp",
        "can_resend": False,
    }

    if request.method != "POST":
        return render(request, "accounts/verify_otp.html", ctx)

    attempts = request.session.get("login_otp_attempts", 0)
    if attempts >= OTP_MAX_ATTEMPTS:
        LoginOTP.objects.filter(user=user, is_verified=False).delete()
        request.session.pop("otp_user_id", None)
        request.session.pop("login_otp_attempts", None)
        messages.error(request, "Too many incorrect OTP attempts. Please log in again.")
        return redirect("login")

    otp_record = LoginOTP.objects.filter(user=user, is_verified=False).order_by("-created_at").first()
    if otp_record is None:
        ctx["error"] = "OTP not found. Please log in again."
        return render(request, "accounts/verify_otp.html", ctx)

    if timezone.now() > otp_record.created_at + timedelta(minutes=5):
        otp_record.delete()
        ctx["error"] = "OTP has expired. Please log in again."
        return render(request, "accounts/verify_otp.html", ctx)

    entered = request.POST.get("otp", "").strip()
    if hmac.compare_digest(entered, otp_record.otp):
        otp_record.delete()  # single use
        request.session.pop("otp_user_id", None)
        request.session.pop("login_otp_attempts", None)
        login(request, user)  # rotates the session key
        return redirect("dashboard")

    request.session["login_otp_attempts"] = attempts + 1
    ctx["error"] = f"Incorrect OTP. {OTP_MAX_ATTEMPTS - attempts - 1} attempt(s) remaining."
    return render(request, "accounts/verify_otp.html", ctx)


def _send_sms_otp(destination, otp):
    """Send SMS through Twilio REST API; credentials come only from environment."""
    sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    sender = os.environ.get("TWILIO_FROM_NUMBER", "").strip()
    if not (sid and token and sender):
        return False, "SMS service is not configured yet. Please use email reset or contact the administrator."
    destination = "".join(ch for ch in destination if ch.isdigit() or ch == "+")
    if destination.startswith("+"):
        pass
    elif len(destination) == 10 and destination.isdigit():
        destination = "+91" + destination
    elif len(destination) == 12 and destination.startswith("91") and destination.isdigit():
        destination = "+" + destination
    else:
        return False, "Please update the registered mobile with a valid Indian 10-digit number or use email reset."
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    body = urllib.parse.urlencode({
        "To": destination,
        "From": sender,
        "Body": f"Your KharchSetu password reset OTP is {otp}. It expires in 5 minutes. Do not share it.",
    }).encode("utf-8")
    auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
    req = urllib.request.Request(url, data=body, headers={"Authorization": f"Basic {auth}"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            if 200 <= response.status < 300:
                return True, ""
            return False, "SMS provider did not accept the message. Please use email reset."
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False, "Could not send SMS right now. Please use email reset or try again later."


# ============================================================
# FORGOT PASSWORD
# ============================================================

def forgot_password_choice(request):

    return render(
        request,
        "accounts/forgot_password_choice.html"
    )


# ============================================================
# SEND PASSWORD RESET OTP
# ============================================================

def send_password_reset_otp(request):

    if request.method != "POST":

        return redirect(
            "forgot_password"
        )

    method = request.POST.get(
        "method",
        ""
    ).strip().lower()

    identifier = request.POST.get(
        "identifier",
        ""
    ).strip()

    if not identifier:

        return render(
            request,
            "accounts/forgot_password_choice.html",
            {
                "error":
                "Please enter your registered email, user ID or mobile number."
            }
        )

    user = None

    # ========================================================
    # EMAIL / USER ID
    # ========================================================

    if method == "email":

        user = User.objects.filter(
            email__iexact=identifier
        ).first()

        if user is None:

            user = User.objects.filter(
                username__iexact=identifier
            ).first()

        if user is None:

            return render(
                request,
                "accounts/forgot_password_choice.html",
                {
                    "error":
                    "No account found with this email or user ID."
                }
            )

    # ========================================================
    # REGISTERED MOBILE
    # ========================================================

    elif method == "mobile":

        mobile = identifier

        if not mobile.isdigit():

            return render(
                request,
                "accounts/forgot_password_choice.html",
                {
                    "error":
                    "Mobile number must contain only numbers."
                }
            )

        if len(mobile) < 10 or len(mobile) > 15:

            return render(
                request,
                "accounts/forgot_password_choice.html",
                {
                    "error":
                    "Please enter a valid registered mobile number."
                }
            )

        try:

            profile = UserProfile.objects.get(
                mobile=mobile
            )

            user = profile.user

        except UserProfile.DoesNotExist:

            return render(
                request,
                "accounts/forgot_password_choice.html",
                {
                    "error":
                    "No account found with this registered mobile number."
                }
            )

    else:

        return render(
            request,
            "accounts/forgot_password_choice.html",
            {
                "error":
                "Please select a valid verification method."
            }
        )

    # ========================================================
    # GET USER PROFILE
    # ========================================================

    try:

        profile = UserProfile.objects.get(
            user=user
        )

    except UserProfile.DoesNotExist:

        profile = None

    # ========================================================
    # MOBILE SAFETY CHECK
    # ========================================================

    if method == "mobile":

        if profile is None or not profile.mobile:

            return render(
                request,
                "accounts/forgot_password_choice.html",
                {
                    "error":
                    "No registered mobile number is linked to this account."
                }
            )

    # ========================================================
    # DELETE OLD PASSWORD RESET OTP
    # ========================================================

    PasswordResetOTP.objects.filter(
        user=user
    ).delete()

    # ========================================================
    # GENERATE NEW 6-DIGIT OTP
    # ========================================================

    otp = generate_otp()

    # ========================================================
    # SAVE OTP
    # ========================================================

    PasswordResetOTP.objects.create(
        user=user,
        otp=otp
    )

    # ========================================================
    # SAVE PASSWORD RESET SESSION
    # ========================================================

    request.session[
        "password_reset_user_id"
    ] = user.id

    request.session[
        "password_reset_method"
    ] = method

    request.session[
        "password_reset_email"
    ] = user.email

    # ========================================================
    # EMAIL OTP
    # ========================================================

    if method == "email":

        email_subject = "KharchSetu Password Reset OTP"

        email_message = f"""
Hello {user.username},

Your KharchSetu password reset OTP is:

{otp}

This OTP is valid for 5 minutes.

If you did not request a password reset, please ignore this email.

Regards,
KharchSetu
Developed by Subhash
"""

        try:
            sent_count = send_mail(
                subject=email_subject,
                message=email_message,
                from_email=None,
                recipient_list=[user.email],
                fail_silently=False
            )
        except Exception:
            sent_count = 0
        if not sent_count:
            PasswordResetOTP.objects.filter(user=user).delete()
            request.session.pop("password_reset_user_id", None)
            request.session.pop("password_reset_method", None)
            request.session.pop("password_reset_email", None)
            return render(request, "accounts/forgot_password_choice.html", {"error": "We could not send the email OTP. Check email SMTP settings or try again later."})


    # ========================================================
    # MOBILE OTP
    # ========================================================

    elif method == "mobile":
        sent, sms_error = _send_sms_otp(profile.mobile if profile else "", otp)
        if not sent:
            PasswordResetOTP.objects.filter(user=user).delete()
            request.session.pop("password_reset_user_id", None)
            request.session.pop("password_reset_method", None)
            request.session.pop("password_reset_email", None)
            return render(request, "accounts/forgot_password_choice.html", {"error": sms_error})

    # ========================================================
    # OPEN OTP VERIFICATION PAGE
    # ========================================================

    return redirect(
        "verify_password_reset_otp"
    )


# ============================================================
# VERIFY PASSWORD RESET OTP
# ============================================================

def verify_password_reset_otp(request):

    user_id = request.session.get(
        "password_reset_user_id"
    )

    if not user_id:

        return redirect(
            "forgot_password"
        )

    try:

        user = User.objects.get(
            id=user_id
        )

    except User.DoesNotExist:

        return redirect(
            "forgot_password"
        )

    if request.method == "POST":

        entered_otp = request.POST.get(
            "otp",
            ""
        ).strip()

        try:

            otp_record = PasswordResetOTP.objects.filter(
                user=user,
                is_verified=False
            ).latest(
                "created_at"
            )

        except PasswordResetOTP.DoesNotExist:

            return render(
                request,
                "accounts/verify_password_reset_otp.html",
                {
                    "error":
                    "OTP not found. Please request a new OTP."
                }
            )

        if timezone.now() > (
            otp_record.created_at
            + timedelta(minutes=5)
        ):

            otp_record.delete()

            return render(
                request,
                "accounts/verify_password_reset_otp.html",
                {
                    "error":
                    "OTP has expired. Please request a new OTP."
                }
            )

        if entered_otp == otp_record.otp:

            otp_record.is_verified = True

            otp_record.save()

            request.session[
                "password_reset_verified"
            ] = True

            return redirect(
                "password_reset_set_new"
            )

        return render(
            request,
            "accounts/verify_password_reset_otp.html",
            {
                "error":
                "Incorrect OTP. Please try again."
            }
        )

    return render(
        request,
        "accounts/verify_password_reset_otp.html"
    )


# ============================================================
# SET NEW PASSWORD AFTER OTP VERIFICATION
# ============================================================

def password_reset_set_new(request):

    user_id = request.session.get(
        "password_reset_user_id"
    )

    verified = request.session.get(
        "password_reset_verified"
    )

    if not user_id or not verified:

        return redirect(
            "forgot_password"
        )

    try:

        user = User.objects.get(
            id=user_id
        )

    except User.DoesNotExist:

        return redirect(
            "forgot_password"
        )

    if request.method == "POST":

        form = SetPasswordForm(
            user=user,
            data=request.POST
        )

        if form.is_valid():

            form.save()

            PasswordResetOTP.objects.filter(
                user=user
            ).delete()

            request.session.pop(
                "password_reset_user_id",
                None
            )

            request.session.pop(
                "password_reset_email",
                None
            )

            request.session.pop(
                "password_reset_method",
                None
            )

            request.session.pop(
                "password_reset_verified",
                None
            )

            return redirect(
                "password_reset_complete"
            )

    else:

        form = SetPasswordForm(
            user=user
        )

    return render(
        request,
        "accounts/password_reset_set_new.html",
        {
            "form": form
        }
    )


# ============================================================
# PROFILE / SETTINGS
# ============================================================

@login_required
def profile_settings(request):

    profile, created = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={
            "full_name": request.user.get_full_name()
            or request.user.username,
            "age": 18,
            "mobile": ""
        }
    )

    if request.method == "POST":

        form = ProfileSettingsForm(
            request.POST,
            request.FILES,
            instance=profile,
            user=request.user
        )

        if form.is_valid():

            form.save()

            new_username = form.cleaned_data[
                "username"
            ].strip()

            if new_username != request.user.username:

                request.user.username = new_username

                request.user.save(
                    update_fields=[
                        "username"
                    ]
                )

            messages.success(request, "Profile updated successfully.")
            return redirect(
                "profile_settings"
            )

    else:

        form = ProfileSettingsForm(
            instance=profile,
            user=request.user
        )

    return render(
        request,
        "accounts/profile_settings.html",
        {
            "form": form,
            "profile": profile
        }
    )


# ============================================================
# CHANGE PASSWORD
# ============================================================

@login_required
def change_password(request):

    if request.method == "POST":

        form = ChangePasswordForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():

            new_password = form.cleaned_data[
                "new_password"
            ]

            request.user.set_password(
                new_password
            )

            request.user.save()

            update_session_auth_hash(
                request,
                request.user
            )

            messages.success(request, "Password changed successfully.")
            return redirect(
                "profile_settings"
            )

    else:

        form = ChangePasswordForm(
            user=request.user
        )

    return render(
        request,
        "accounts/change_password.html",
        {
            "form": form
        }
    )


# ============================================================
# LOGOUT
# ============================================================

def user_logout(request):

    logout(request)

    return redirect(
        "login"
    )