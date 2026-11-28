from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class LoginPageTests(TestCase):
    def test_root_redirects_to_login(self):
        response = self.client.get("/")

        self.assertRedirects(response, reverse("login"))

    def test_login_page_renders_with_self_hosted_backgrounds(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()

        # New cinematic slideshow uses local, self-hosted WebP images.
        self.assertIn("bg-01-desk.webp", content)
        self.assertIn("bg-05-mobile.webp", content)
        self.assertEqual(content.count('class="login-slide"'), 4)
        self.assertEqual(content.count('class="login-slide active"'), 1)

        # No dependency on an external image CDN.
        self.assertNotIn("pexels.com", content)

    def test_login_page_keeps_brand_logo(self):
        response = self.client.get(reverse("login"))
        self.assertIn("kharchsetu-logo.jpeg", response.content.decode())

    def test_signup_page_renders(self):
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 200)

    def test_forgot_password_choice_renders(self):
        response = self.client.get(reverse("forgot_password"))
        self.assertEqual(response.status_code, 200)

    def test_password_reset_confirm_template_has_valid_back_link(self):
        """The reset-confirm page used a non-existent 'password_reset' URL."""
        from django.template.loader import render_to_string

        html = render_to_string("accounts/password_reset_confirm.html")
        self.assertIn(reverse("forgot_password"), html)


class DashboardAccessTests(TestCase):
    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
