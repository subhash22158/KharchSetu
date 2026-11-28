from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from expenses.models import Expense
from income.models import Income


class DashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="StrongPass!234",
        )
        self.other = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="StrongPass!234",
        )

        Income.objects.create(
            user=self.user,
            amount=Decimal("50000.00"),
            income_type="Salary",
            date=date(2026, 11, 1),
            description="Salary",
        )
        Income.objects.create(
            user=self.user,
            amount=Decimal("5000.00"),
            income_type="Freelance",
            date=date(2026, 11, 5),
            description="Side project",
        )
        Expense.objects.create(
            user=self.user,
            amount=Decimal("12000.00"),
            category="Rent",
            date=date(2026, 11, 2),
            description="Rent",
            payment_mode="Bank Transfer",
        )

        # Another user's records must never affect these totals.
        Income.objects.create(
            user=self.other,
            amount=Decimal("999999.00"),
            income_type="Business",
            date=date(2026, 11, 3),
            description="Other user",
        )
        Expense.objects.create(
            user=self.other,
            amount=Decimal("888888.00"),
            category="Other",
            date=date(2026, 11, 3),
            description="Other user",
            payment_mode="Cash",
        )

    def test_dashboard_totals_use_authenticated_users_records(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_income"], Decimal("55000.00"))
        self.assertEqual(response.context["total_expenses"], Decimal("12000.00"))
        self.assertEqual(response.context["current_balance"], Decimal("43000.00"))

    def test_dashboard_renders_cinematic_hero_without_external_images(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))
        content = response.content.decode()

        self.assertIn("hero-slideshow", content)
        self.assertIn("bg-03-growth.webp", content)
        self.assertNotIn("pexels.com", content)

    def test_dashboard_page_is_well_formed(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))
        content = response.content.decode()

        self.assertTrue(content.rstrip().endswith("</html>"))
        self.assertIn("</footer>", content)
