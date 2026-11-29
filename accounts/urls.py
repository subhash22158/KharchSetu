from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views

from . import views


urlpatterns = [

    # ========================================================
    # SIGNUP
    # ========================================================

    path(
        "signup/",
        views.signup,
        name="signup"
    ),

    # ========================================================
    # LOGIN
    # ========================================================

    path(
        "login/",
        views.user_login,
        name="login"
    ),

    path(
        "verify-signup-otp/",
        views.verify_signup_otp,
        name="verify_signup_otp"
    ),

    path(
        "verify-login-otp/",
        views.verify_login_otp,
        name="verify_login_otp"
    ),

    # ========================================================
    # LOGOUT
    # ========================================================

    path(
        "logout/",
        views.user_logout,
        name="logout"
    ),

    # ========================================================
    # PROFILE
    # ========================================================

    path(
        "profile/",
        views.profile_settings,
        name="profile_settings"
    ),

    # ========================================================
    # CHANGE PASSWORD
    # ========================================================

    path(
        "change-password/",
        views.change_password,
        name="change_password"
    ),

    # ========================================================
    # FORGOT PASSWORD - EMAIL / MOBILE CHOICE
    # ========================================================

    path(
        "forgot-password/",
        views.forgot_password_choice,
        name="forgot_password"
    ),

    # ========================================================
    # SEND PASSWORD RESET OTP
    # ========================================================

    path(
        "forgot-password/send-otp/",
        views.send_password_reset_otp,
        name="send_password_reset_otp"
    ),

    # ========================================================
    # VERIFY PASSWORD RESET OTP
    # ========================================================

    path(
        "forgot-password/verify-otp/",
        views.verify_password_reset_otp,
        name="verify_password_reset_otp"
    ),

    # ========================================================
    # SET NEW PASSWORD AFTER OTP
    # ========================================================

    path(
        "forgot-password/set-new-password/",
        views.password_reset_set_new,
        name="password_reset_set_new"
    ),

    # ========================================================
    # PASSWORD RESET COMPLETE
    # ========================================================

    path(
        "reset-password/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/password_reset_complete.html"
        ),
        name="password_reset_complete"
    ),

    # ========================================================
    # OLD DJANGO EMAIL RESET FLOW
    # ========================================================
    # इसे अभी रखा गया है ताकि existing working reset
    # system अचानक break न हो.

    path(
        "forgot-password/email-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="accounts/password_reset.html",
            email_template_name="accounts/password_reset_email.txt",
            subject_template_name="accounts/password_reset_subject.txt",
            success_url=reverse_lazy(
                "password_reset_done"
            ),
        ),
        name="password_reset_email_reset"
    ),

    path(
        "forgot-password/email-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="accounts/password_reset_done.html"
        ),
        name="password_reset_done"
    ),

    path(
        "reset-password/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            success_url=reverse_lazy(
                "password_reset_complete"
            ),
        ),
        name="password_reset_confirm"
    ),
]