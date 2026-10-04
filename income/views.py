from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect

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
                transaction_id=income.transaction_id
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