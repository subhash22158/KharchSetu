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

    def build_row(budget, spent):
        percent = float(spent / budget.amount * 100) if budget.amount else 0.0
        if percent >= 100:
            state = "over"
        elif percent >= budget.alert_threshold:
            state = "warn"
        else:
            state = "ok"
        return {
            "budget": budget,
            "spent": spent,
            "remaining": budget.amount - spent,
            "percent": round(percent, 1),
            "bar": min(percent, 100),
            "state": state,
        }

    rows = []
    overall = budgets.filter(category="").first()
    if overall:
        spent = sum(category_spend.values(), Decimal("0"))
        rows.append(build_row(overall, spent))

    for budget in budgets.exclude(category=""):
        spent = category_spend.get(budget.category, Decimal("0"))
        rows.append(build_row(budget, spent))

    alerts = [r for r in rows if r["state"] != "ok"]

    # Monthly history: overall budget vs actual spend for the 6 months up to the selected month.
    history = []
    for back in range(5, -1, -1):
        index = selected_month.year * 12 + selected_month.month - 1 - back
        h_month = date(index // 12, index % 12 + 1, 1)
        h_end = date(h_month.year, h_month.month, monthrange(h_month.year, h_month.month)[1])
        h_spent = Expense.objects.filter(
            user=request.user, date__range=(h_month, h_end)
        ).aggregate(t=Sum("amount"))["t"] or Decimal("0")
        h_budget = Budget.objects.filter(user=request.user, month=h_month, category="").first()
        history.append({
            "label": h_month.strftime("%b %Y"),
            "spent": float(h_spent),
            "budget": float(h_budget.amount) if h_budget else 0,
        })

    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            cleaned_month = month_start(form.cleaned_data["month"])
            category = form.cleaned_data["category"]
            budget, created = Budget.objects.update_or_create(
                user=request.user,
                month=cleaned_month,
                category=category,
                defaults={
                    "amount": form.cleaned_data["amount"],
                    "alert_threshold": form.cleaned_data["alert_threshold"],
                },
            )
            messages.success(request, "Budget saved successfully." if created else "Budget updated successfully.")
            return redirect(f"/budget/?month={cleaned_month:%Y-%m}")
    else:
        form = BudgetForm(user=request.user, initial={"month": selected_month.strftime("%Y-%m"), "alert_threshold": 80})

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
        "alerts": alerts,
        "history": history,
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
