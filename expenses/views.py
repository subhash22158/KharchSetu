from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import get_object_or_404, render, redirect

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
                receipt=expense.receipt,
                expense_record=expense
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

@login_required
def edit_expense(request, expense_id):
    expense = get_object_or_404(Expense, id=expense_id, user=request.user)
    if request.method == "POST":
        form = ExpenseForm(request.POST, request.FILES, instance=expense, user=request.user)
        if form.is_valid():
            expense = form.save(commit=False)
            if hasattr(form, "selected_custom_category"):
                expense.custom_category = form.selected_custom_category
            expense.save()
            ledger = expense.ledger_entries.filter(user=request.user).first()
            if ledger:
                ledger.amount = expense.amount
                ledger.date = expense.date
                ledger.description = expense.description
                ledger.category = expense.category
                ledger.payment_mode = expense.payment_mode
                ledger.payment_app = expense.payment_app
                ledger.transaction_id = expense.transaction_id
                ledger.receipt = expense.receipt
                ledger.save()
            messages.success(request, "Expense updated successfully.")
            return redirect("ledger")
    else:
        form = ExpenseForm(instance=expense, user=request.user)
    return render(request, "expenses/add_expense.html", {"form": form, "is_edit": True, "record": expense})


@login_required
def delete_expense(request, expense_id):
    if request.method == "POST":
        expense = get_object_or_404(Expense, id=expense_id, user=request.user)
        expense.delete()
        messages.success(request, "Expense deleted successfully.")
    return redirect("ledger")
