from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from expenses.models import Expense
from income.models import Income
from ledger.models import Ledger
from budget.models import Budget


def month_shift(year, month, offset):
    index = year * 12 + (month - 1) + offset
    return index // 12, index % 12 + 1


@login_required
def dashboard_home(request):
    user = request.user
    today = timezone.localdate()

    total_expenses = Expense.objects.filter(user=user).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    total_income = Income.objects.filter(user=user).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    current_balance = total_income - total_expenses

    recent_transactions = Ledger.objects.filter(user=user).order_by("-date", "-created_at")[:8]

    category_rows = (
        Expense.objects.filter(user=user)
        .values("category")
        .annotate(total=Sum("amount"))
        .order_by("-total")[:8]
    )
    category_labels = [row["category"] or "Other" for row in category_rows]
    category_values = [float(row["total"] or 0) for row in category_rows]

    monthly_labels = []
    monthly_income = []
    monthly_expense = []
    for offset in range(-5, 1):
        year, month = month_shift(today.year, today.month, offset)
        start = date(year, month, 1)
        end = date(year, month, monthrange(year, month)[1])
        monthly_labels.append(start.strftime("%b"))
        monthly_income.append(float(Income.objects.filter(user=user, date__range=(start, end)).aggregate(total=Sum("amount"))["total"] or 0))
        monthly_expense.append(float(Expense.objects.filter(user=user, date__range=(start, end)).aggregate(total=Sum("amount"))["total"] or 0))

    # Weekly (last 7 days) report data
    weekly_labels = []
    weekly_income = []
    weekly_expense = []
    for days_ago in range(6, -1, -1):
        d = today - timedelta(days=days_ago)
        weekly_labels.append(d.strftime("%a"))
        weekly_income.append(float(Income.objects.filter(user=user, date=d).aggregate(total=Sum("amount"))["total"] or 0))
        weekly_expense.append(float(Expense.objects.filter(user=user, date=d).aggregate(total=Sum("amount"))["total"] or 0))

    # Histogram buckets for expense amounts
    hist_labels = ["0-500", "501-2K", "2K-5K", "5K-10K", "10K+"]
    hist_values = [
        Expense.objects.filter(user=user, amount__lte=500).count(),
        Expense.objects.filter(user=user, amount__gt=500, amount__lte=2000).count(),
        Expense.objects.filter(user=user, amount__gt=2000, amount__lte=5000).count(),
        Expense.objects.filter(user=user, amount__gt=5000, amount__lte=10000).count(),
        Expense.objects.filter(user=user, amount__gt=10000).count(),
    ]

    current_month = today.replace(day=1)
    overall_budget = Budget.objects.filter(user=user, month=current_month, category="").first()
    month_expense = Expense.objects.filter(user=user, date__year=today.year, date__month=today.month).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    budget_percent = min(100, float(month_expense / overall_budget.amount * 100)) if overall_budget and overall_budget.amount else 0
    budget_remaining = (overall_budget.amount - month_expense) if overall_budget else Decimal("0")

    return render(request, "dashboard/dashboard.html", {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "current_balance": current_balance,
        "recent_transactions": recent_transactions,
        "category_labels": category_labels,
        "category_values": category_values,
        "monthly_labels": monthly_labels,
        "monthly_income": monthly_income,
        "monthly_expense": monthly_expense,
        "weekly_labels": weekly_labels,
        "weekly_income": weekly_income,
        "weekly_expense": weekly_expense,
        "hist_labels": hist_labels,
        "hist_values": hist_values,
        "overall_budget": overall_budget,
        "month_expense": month_expense,
        "budget_percent": budget_percent,
        "budget_remaining": budget_remaining,
    })
