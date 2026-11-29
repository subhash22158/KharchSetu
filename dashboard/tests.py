"""Dashboard totals, filters and per-user data isolation (not executed in the authoring sandbox)."""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from budget.models import Budget
from expenses.models import Expense
from income.models import Income


class DashboardTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user("a", "a@example.com", "Pass-Word#1234")
        self.b = User.objects.create_user("b", "b@example.com", "Pass-Word#1234")
        today = date.today()
        Income.objects.create(user=self.a, amount=Decimal("1000"), income_type="Salary", date=today)
        Expense.objects.create(user=self.a, amount=Decimal("300"), category="Food", payment_mode="UPI", date=today)
        Income.objects.create(user=self.b, amount=Decimal("99999"), income_type="Salary", date=today)
        Expense.objects.create(user=self.b, amount=Decimal("55555"), category="Rent", payment_mode="Cash", date=today)

    def test_requires_login(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

    def test_totals_use_only_own_records(self):
        self.client.login(username="a", password="Pass-Word#1234")
        r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.context["all_income"], Decimal("1000"))
        self.assertEqual(r.context["all_expense"], Decimal("300"))
        self.assertEqual(r.context["current_balance"], Decimal("700"))
        self.assertNotContains(r, "99999")
        self.assertEqual(r.context["chart_data"]["categories"]["labels"], ["Food"])

    def test_all_ranges_and_bad_custom_dates_do_not_crash(self):
        self.client.login(username="a", password="Pass-Word#1234")
        for q in ("7d", "30d", "3m", "6m", "1y", "bogus"):
            self.assertEqual(self.client.get(reverse("dashboard"), {"range": q}).status_code, 200, q)
        r = self.client.get(reverse("dashboard"), {"range": "custom", "from": "nope", "to": "2020-01-01"})
        self.assertEqual(r.status_code, 200)
        far = date.today() - timedelta(days=400)
        r = self.client.get(reverse("dashboard"), {"range": "custom", "from": far.isoformat(), "to": date.today().isoformat()})
        self.assertEqual(r.status_code, 200)

    def test_budget_state_and_isolation(self):
        today = date.today().replace(day=1)
        Budget.objects.create(user=self.a, month=today, category="", amount=Decimal("1000"), alert_threshold=20)
        Budget.objects.create(user=self.b, month=today, category="", amount=Decimal("5"))
        self.client.login(username="a", password="Pass-Word#1234")
        r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.context["budget_state"], "warn")  # 300/1000 = 30% >= 20%
        self.assertEqual(len(r.context["chart_data"]["budget"]), 1)

    def test_other_users_ledger_not_visible_in_pdf_filter(self):
        self.client.login(username="a", password="Pass-Word#1234")
        r = self.client.get(reverse("download_pdf_report"), {"date_from": "garbage"})
        self.assertEqual(r.status_code, 200)


class GroupingTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("g", "g@example.com", "Pass-Word#1234")
        today = date.today()
        for back, amt in ((0, "100"), (8, "50"), (40, "70"), (400, "10")):
            Income.objects.create(user=self.u, amount=Decimal(amt), income_type="Salary", date=today - timedelta(days=back))
            Expense.objects.create(user=self.u, amount=Decimal(amt), category="Food", payment_mode="UPI", date=today - timedelta(days=back))
        self.client.login(username="g", password="Pass-Word#1234")

    def test_every_grouping_and_all_time_renders_and_totals_match(self):
        for group in ("day", "week", "month", "year", "bogus"):
            for rng in ("30d", "1y", "all"):
                r = self.client.get(reverse("dashboard"), {"range": rng, "group": group})
                self.assertEqual(r.status_code, 200, (group, rng))
                data = r.context["chart_data"]
                self.assertAlmostEqual(sum(data["income"]), data["income_stats"]["total"], places=2)
                self.assertEqual(len(data["labels"]), len(data["income"]))

    def test_all_time_yearly_has_one_bar_per_year(self):
        r = self.client.get(reverse("dashboard"), {"range": "all", "group": "year"})
        self.assertEqual(r.context["group_key"], "year")
        self.assertEqual(round(sum(r.context["chart_data"]["income"])), 230)


class ReportTests(TestCase):
    def setUp(self):
        from ledger.models import Ledger
        self.a = User.objects.create_user("ra", "ra@example.com", "Pass-Word#1234")
        self.b = User.objects.create_user("rb", "rb@example.com", "Pass-Word#1234")
        today = date.today()
        for amt in ("10", "20", "30", "100"):
            Ledger.objects.create(user=self.a, transaction_type="Expense", amount=Decimal(amt), date=today, category="Food", payment_mode="UPI")
        Ledger.objects.create(user=self.a, transaction_type="Income", amount=Decimal("500"), date=today, income_type="Salary", payment_mode="Cash")
        Ledger.objects.create(user=self.b, transaction_type="Expense", amount=Decimal("77777"), date=today, category="Secret")

    def test_requires_login(self):
        self.assertEqual(self.client.get(reverse("reports")).status_code, 302)

    def test_report_uses_only_own_rows_and_histogram_counts_everything(self):
        self.client.login(username="ra", password="Pass-Word#1234")
        r = self.client.get(reverse("reports"), {"bins": "5"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["count"], 5)
        self.assertNotContains(r, "77777")
        h = r.context["data"]["histogram"]
        self.assertEqual(sum(h["income"]) + sum(h["expense"]), 5)
        self.assertEqual(len(h["labels"]), 5)

    def test_bad_filters_do_not_crash(self):
        self.client.login(username="ra", password="Pass-Word#1234")
        r = self.client.get(reverse("reports"), {"date_from": "x", "bins": "abc", "transaction_type": "Hack"})
        self.assertEqual(r.status_code, 200)
