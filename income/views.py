from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import get_object_or_404, render, redirect

from .forms import IncomeForm
from ledger.models import Ledger


@login_required
def add_income(request):

    if request.method == "POST":

        form = IncomeForm(request.POST)

        if form.is_valid():

            income = form.save(commit=False)

            income.user = request.user

            income.save()

            # Automatically create detailed Ledger entry
            Ledger.objects.create(
                user=request.user,
                transaction_type="Income",
                amount=income.amount,
                date=income.date,
                description=income.description,
                income_type=income.income_type,
                payment_mode=income.payment_mode,
                payment_app=income.payment_app,
                transaction_id=income.transaction_id,
                income_record=income
            )

            return redirect("dashboard")

    else:

        form = IncomeForm()

    return render(
        request,
        "income/add_income.html",
        {
            "form": form
        }
    )

@login_required
def edit_income(request, income_id):
    income = get_object_or_404(Income, id=income_id, user=request.user)
    if request.method == "POST":
        form = IncomeForm(request.POST, instance=income)
        if form.is_valid():
            income = form.save()
            ledger = income.ledger_entries.filter(user=request.user).first()
            if ledger:
                ledger.amount = income.amount
                ledger.date = income.date
                ledger.description = income.description
                ledger.income_type = income.income_type
                ledger.payment_mode = income.payment_mode
                ledger.payment_app = income.payment_app
                ledger.transaction_id = income.transaction_id
                ledger.save()
            messages.success(request, "Income updated successfully.")
            return redirect("ledger")
    else:
        form = IncomeForm(instance=income)
    return render(request, "income/add_income.html", {"form": form, "is_edit": True, "record": income})


@login_required
def delete_income(request, income_id):
    if request.method == "POST":
        income = get_object_or_404(Income, id=income_id, user=request.user)
        income.delete()
        messages.success(request, "Income deleted successfully.")
    return redirect("ledger")
