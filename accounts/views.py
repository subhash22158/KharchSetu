import random
import os
import threading
import base64
import urllib.parse
import urllib.request
import urllib.error
from datetime import timedelta

from django.contrib.auth.decorators import login_required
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


def send_kharchsetu_email(subject, message, recipient_list):
    """Send email via Brevo or Resend HTTP API (works on Render free tier), else Django SMTP."""
    import json

    brevo_api_key = os.environ.get("BREVO_API_KEY", "").strip()
    if brevo_api_key and recipient_list:
        sender_email = os.environ.get(
            "BREVO_SENDER_EMAIL",
            os.environ.get("EMAIL_HOST_USER", "noreply@kharchsetu.app"),
        ).strip()
        payload = json.dumps({
            "sender": {"name": "KharchSetu", "email": sender_email},
            "to": [{"email": e} for e in recipient_list],
            "subject": subject,
            "textContent": message,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=payload,
            headers={
                "api-key": brevo_api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                print("BREVO EMAIL SENT:", resp.status, recipient_list, flush=True)
                return True
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            print("BREVO EMAIL ERROR:", exc.code, body, flush=True)
            return False
        except Exception as exc:
            print("BREVO EMAIL ERROR:", exc, flush=True)
            return False

    resend_api_key = os.environ.get("RESEND_API_KEY", "").strip()
    from_email = os.environ.get("RESEND_FROM_EMAIL", "KharchSetu <onboarding@resend.dev>").strip()

    if resend_api_key and recipient_list:
        payload = json.dumps({
            "from": from_email,
            "to": list(recipient_list),
            "subject": subject,
            "text": message,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=payload,
            headers={
                "Authorization": f"Bearer {resend_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                print("RESEND EMAIL SENT:", resp.status, recipient_list)
                return True
        except Exception as exc:
            print("RESEND EMAIL ERROR:", exc)
            return False

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=None,
            recipient_list=recipient_list,
            fail_silently=False,
        )
        return True
    except Exception as exc:
        print("SMTP EMAIL ERROR:", exc)
        return False


# ============================================================
# SIGNUP
# ============================================================

def signup(request):

    if request.method == "POST":

        form = SignupForm(request.POST)

        if form.is_valid():

            user = User.objects.create_user(
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"]
            )

            UserProfile.objects.create(
                user=user,
                full_name=form.cleaned_data["full_name"],
                age=form.cleaned_data["age"],
                mobile=form.cleaned_data["mobile"]
            )

            return redirect("login")

    else:

        form = SignupForm()

    return render(
        request,
        "accounts/signup.html",
        {
            "form": form
        }
    )


# ============================================================
# LOGIN
# ============================================================

def user_login(request):

    if request.method == "POST":

        username = request.POST.get(
            "username",
            ""
        ).strip()

        password = request.POST.get(
            "password",
            ""
        )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is None:

            return render(
                request,
                "accounts/login.html",
                {
                    "error":
                    "Incorrect username or password. Please try again."
                }
            )

        # Allow instant login when REQUIRE_LOGIN_OTP is not enabled (default on free hosting)
        if os.environ.get("REQUIRE_LOGIN_OTP", "False").strip().lower() not in ("1", "true", "yes", "on"):
            login(request, user)
            return redirect("dashboard")

        LoginOTP.objects.filter(
            user=user
        ).delete()

        otp = str(
            random.randint(
                100000,
                999999
            )
        )

        LoginOTP.objects.create(
            user=user,
            otp=otp
        )

        print("================================")
        print("KHARCHSETU LOGIN OTP:", otp)
        print("================================")

        # Send email in the background so a slow SMTP server does not hold
        # the login request open. Email delivery itself still depends on the provider.
        if user.email:
            email_kwargs = {
                "subject": "KharchSetu Login OTP",
                "message": (
                    f"Hello {user.username},\n\n"
                    f"Your KharchSetu login OTP is: {otp}\n\n"
                    "This OTP is valid for 5 minutes.\n\n"
                    "If you did not try to login, please ignore this email.\n\n"
                    "Regards,\nKharchSetu\nDeveloped by Subhash"
                ),
                "recipient_list": [user.email],
            }
            threading.Thread(
                target=send_kharchsetu_email,
                kwargs=email_kwargs,
                daemon=True,
                name="kharchsetu-login-otp-email",
            ).start()

        request.session[
            "otp_user_id"
        ] = user.id
        request.session["login_otp_attempts"] = 0
        request.session.set_expiry(10 * 60)

        return redirect(
            "verify_login_otp"
        )

    return render(
        request,
        "accounts/login.html"
    )


# ============================================================
# VERIFY LOGIN OTP
# ============================================================

def verify_login_otp(request):

    user_id = request.session.get(
        "otp_user_id"
    )

    if not user_id:

        return redirect(
            "login"
        )

    try:

        user = User.objects.get(
            id=user_id
        )

    except User.DoesNotExist:

        return redirect(
            "login"
        )

    if request.method == "POST":

        entered_otp = request.POST.get(
            "otp",
            ""
        ).strip()
        attempts = request.session.get("login_otp_attempts", 0)
        if attempts >= 5:
            LoginOTP.objects.filter(user=user, is_verified=False).delete()
            request.session.pop("otp_user_id", None)
            request.session.pop("login_otp_attempts", None)
            return render(request, "accounts/verify_otp.html", {"error": "Too many incorrect OTP attempts. Please login again."})

        try:

            otp_record = LoginOTP.objects.filter(
                user=user,
                is_verified=False
            ).latest(
                "created_at"
            )

        except LoginOTP.DoesNotExist:

            return render(
                request,
                "accounts/verify_otp.html",
                {
                    "error":
                    "OTP not found. Please login again."
                }
            )

        if timezone.now() > (
            otp_record.created_at
            + timedelta(minutes=5)
        ):

            otp_record.delete()

            return render(
                request,
                "accounts/verify_otp.html",
                {
                    "error":
                    "OTP has expired. Please login again."
                }
            )

        if entered_otp == otp_record.otp:

            otp_record.is_verified = True

            otp_record.save()

            login(
                request,
                user
            )

            request.session.pop(
                "otp_user_id",
                None
            )
            request.session.pop("login_otp_attempts", None)

            return redirect(
                "dashboard"
            )

        request.session["login_otp_attempts"] = attempts + 1
        return render(
            request,
            "accounts/verify_otp.html",
            {
                "error":
                f"Incorrect OTP. Please try again. {4 - attempts} attempts remaining."
            }
        )

    return render(
        request,
        "accounts/verify_otp.html"
    )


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

    otp = str(
        random.randint(
            100000,
            999999
        )
    )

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

        print("================================")
        print("KHARCHSETU PASSWORD RESET OTP")
        print("USER:", user.username)
        print("METHOD: EMAIL")
        print("EMAIL:", user.email)
        print("OTP:", otp)
        print("================================")

        threading.Thread(
            target=send_kharchsetu_email,
            kwargs={
                "subject": email_subject,
                "message": email_message,
                "recipient_list": [user.email],
            },
            daemon=True,
            name="kharchsetu-reset-otp-email",
        ).start()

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