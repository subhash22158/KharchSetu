"""Tests for registration, login identifiers, OTP and data isolation.
NOTE: written without being executed (Django could not be installed in the
authoring sandbox). Run:  python manage.py test accounts dashboard budget
"""
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import UserProfile
from .utils import normalize_mobile


def make_user(username, email, mobile, password="S3cure-Pass!9"):
    user = User.objects.create_user(username=username, email=email, password=password)
    UserProfile.objects.create(user=user, full_name=username.title(), age=25, mobile=mobile)
    return user


class NormalizeTests(TestCase):
    def test_mobile_variants_compare_equal(self):
        self.assertEqual(normalize_mobile("+91 98765 43210"), "9876543210")
        self.assertEqual(normalize_mobile("098765-43210"), "9876543210")
        self.assertEqual(normalize_mobile("9876543210"), "9876543210")


@override_settings(LOGIN_OTP_REQUIRED=False)
class LoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.a = make_user("alice", "alice@example.com", "9876543210", "Alice-Pass#123")
        self.b = make_user("bob", "bob@example.com", "9123456780", "Bob-Pass#12345")

    def test_user_code_generated_and_unique(self):
        self.assertTrue(self.a.userprofile.user_code.startswith("KS"))
        self.assertNotEqual(self.a.userprofile.user_code, self.b.userprofile.user_code)

    def test_login_with_each_identifier(self):
        for ident in ("alice", "ALICE@example.com", self.a.userprofile.user_code, "+91 98765 43210"):
            self.client.logout()
            r = self.client.post(reverse("login"), {"identifier": ident, "password": "Alice-Pass#123"})
            self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False, msg_prefix=ident)

    def test_other_users_password_cannot_open_account(self):
        r = self.client.post(reverse("login"), {"identifier": "alice", "password": "Bob-Pass#12345"})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_lockout_after_repeated_failures(self):
        for _ in range(5):
            self.client.post(reverse("login"), {"identifier": "alice", "password": "wrong"})
        r = self.client.post(reverse("login"), {"identifier": "alice", "password": "Alice-Pass#123"})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(r, "Too many failed attempts")

    def test_logout_ends_session_and_private_pages_redirect(self):
        self.client.login(username="alice", password="Alice-Pass#123")
        self.client.get(reverse("logout"))
        r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.status_code, 302)


@override_settings(LOGIN_OTP_REQUIRED=True)
class LoginOtpTests(TestCase):
    def setUp(self):
        cache.clear()
        make_user("carol", "carol@example.com", "9000000001", "Carol-Pass#123")

    def test_otp_email_sent_and_required(self):
        r = self.client.post(reverse("login"), {"identifier": "carol", "password": "Carol-Pass#123"})
        self.assertRedirects(r, reverse("verify_login_otp"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("_auth_user_id", self.client.session)
        otp = [w for w in mail.outbox[0].body.split() if w.isdigit() and len(w) == 6][0]
        r = self.client.post(reverse("verify_login_otp"), {"otp": otp})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)


class SignupTests(TestCase):
    def payload(self, **over):
        data = {
            "full_name": "Dave Doe", "age": 30, "email": "dave@example.com", "mobile": "9111111111",
            "username": "dave", "password": "Dave-Pass#4567", "confirm_password": "Dave-Pass#4567",
        }
        data.update(over)
        return data

    def test_signup_requires_email_otp_then_creates_verified_account(self):
        r = self.client.post(reverse("signup"), self.payload())
        self.assertRedirects(r, reverse("verify_signup_otp"), fetch_redirect_response=False)
        self.assertFalse(User.objects.filter(username="dave").exists())
        otp = [w for w in mail.outbox[0].body.split() if w.isdigit() and len(w) == 6][0]
        self.client.post(reverse("verify_signup_otp"), {"otp": otp})
        user = User.objects.get(username="dave")
        self.assertTrue(user.userprofile.email_verified)
        self.assertNotEqual(user.password, "Dave-Pass#4567")  # hashed

    def test_wrong_otp_does_not_create_account(self):
        self.client.post(reverse("signup"), self.payload())
        self.client.post(reverse("verify_signup_otp"), {"otp": "000000"})
        self.assertFalse(User.objects.filter(username="dave").exists())

    def test_duplicate_username_email_mobile_rejected(self):
        make_user("erin", "erin@example.com", "9222222222")
        for field, value in (("username", "ERIN"), ("email", "Erin@Example.com"), ("mobile", "+91 92222 22222")):
            r = self.client.post(reverse("signup"), self.payload(**{field: value}))
            self.assertEqual(r.status_code, 200, field)
            self.assertFalse(User.objects.filter(username="dave").exists(), field)
