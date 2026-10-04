from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect

from .forms import ExpenseForm
from .models import CustomCategory
from ledger.models import Ledger


@login_required
def add_expense(request):

    if request.method == "POST":

        form = ExpenseForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        if form.is_valid():

            expense = form.save(commit=False)

            expense.user = request.user

            # If a custom category was selected
            if hasattr(form, "selected_custom_category"):
                expense.custom_category = (
                    form.selected_custom_category
                )

            expense.save()

            # Automatically create detailed Ledger entry
            Ledger.objects.create(
                user=request.user,
                transaction_type="Expense",
                amount=expense.amount,
                date=expense.date,
                description=expense.description,
                category=expense.category,
                payment_mode=expense.payment_mode,
                payment_app=expense.payment_app,
                transaction_id=expense.transaction_id,
                receipt=expense.receipt
            )

            return redirect("dashboard")

    else:

        form = ExpenseForm(
            user=request.user
        )

    return render(
        request,
        "expenses/add_expense.html",
        {
            "form": form
        }
    )


@login_required
def create_category(request):

    if request.method == "POST":

        category_name = request.POST.get(
            "category_name",
            ""
        ).strip()

        if category_name:

            CustomCategory.objects.get_or_create(
                user=request.user,
                name=category_name
            )

            return redirect("add_expense")

    return render(
        request,
        "expenses/create_category.html"
    )