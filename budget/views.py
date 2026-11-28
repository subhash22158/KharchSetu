from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from expenses.models import Expense
from .forms import BudgetForm
from .models import Budget


def month_start(value):
    return value.replace(day=1)


@login_required
def budget_home(request):
    selected = request.GET.get("month", "").strip()
    try:
        if selected:
            year, month = [int(x) for x in selected.split("-")]
            selected_month = date(year, month, 1)
        else:
            selected_month = month_start(date.today())
    except (ValueError, TypeError):
        selected_month = month_start(date.today())

    budgets = Budget.objects.filter(user=request.user, month=selected_month)
    expenses = Expense.objects.filter(
        user=request.user,
        date__gte=selected_month,
        date__lte=date(selected_month.year, selected_month.month, monthrange(selected_month.year, selected_month.month)[1]),
    )

    category_spend = {
        row["category"]: row["total"] or Decimal("0")
        for row in expenses.values("category").annotate(total=Sum("amount"))
    }

    rows = []
    overall = budgets.filter(category="").first()
    if overall:
        spent = sum(category_spend.values(), Decimal("0"))
        rows.append({"budget": overall, "spent": spent})

    for budget in budgets.exclude(category=""):
        spent = category_spend.get(budget.category, Decimal("0"))
        rows.append({"budget": budget, "spent": spent})

    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            cleaned_month = month_start(form.cleaned_data["month"])
            category = form.cleaned_data["category"]
            budget, created = Budget.objects.update_or_create(
                user=request.user,
                month=cleaned_month,
                category=category,
                defaults={"amount": form.cleaned_data["amount"]},
            )
            messages.success(request, "Budget saved successfully." if created else "Budget updated successfully.")
            return redirect(f"/budget/?month={cleaned_month:%Y-%m}")
    else:
        form = BudgetForm(user=request.user, initial={"month": selected_month.strftime("%Y-%m")})

    total_budget = overall.amount if overall else sum((item["budget"].amount for item in rows), Decimal("0"))
    total_spent = sum(category_spend.values(), Decimal("0"))
    remaining = total_budget - total_spent
    overall_percent = min(100, float((total_spent / overall.amount * 100) if overall and overall.amount else 0))

    return render(request, "budget/budget.html", {
        "form": form,
        "rows": rows,
        "selected_month": selected_month,
        "total_budget": total_budget,
        "total_spent": total_spent,
        "remaining": remaining,
        "overall": overall,
        "overall_percent": overall_percent,
    })


@login_required
def delete_budget(request, budget_id):
    if request.method == "POST":
        budget = get_object_or_404(Budget, id=budget_id, user=request.user)
        month = budget.month
        budget.delete()
        messages.success(request, "Budget deleted successfully.")
        return redirect(f"/budget/?month={month:%Y-%m}")
    return redirect("budget")
