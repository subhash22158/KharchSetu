from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.db.models import Sum

from expenses.models import Expense
from income.models import Income


@login_required
def dashboard_home(request):

    # Total expenses of logged-in user
    total_expenses = (
        Expense.objects
        .filter(user=request.user)
        .aggregate(total=Sum("amount"))["total"] or 0
    )

    # Total income of logged-in user
    total_income = (
        Income.objects
        .filter(user=request.user)
        .aggregate(total=Sum("amount"))["total"] or 0
    )

    # Current balance
    current_balance = total_income - total_expenses

    return render(
        request,
        "dashboard/dashboard.html",
        {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "current_balance": current_balance,
        }
    )