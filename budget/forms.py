from django import forms
from .models import Budget
from expenses.models import CustomCategory, Expense


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ["month", "category", "amount", "alert_threshold"]
        widgets = {
            "month": forms.DateInput(attrs={"type": "month"}),
            "amount": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "placeholder": "Enter budget amount"}),
            "alert_threshold": forms.NumberInput(attrs={"min": "1", "max": "100"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        categories = [("", "Overall monthly budget")]
        categories += [(value, label) for value, label in Expense.EXPENSE_CATEGORIES]
        if user:
            categories += [(f"custom_{c.id}", c.name) for c in CustomCategory.objects.filter(user=user).order_by("name")]
        self.fields["category"].widget = forms.Select(choices=categories)
        self.fields["month"].input_formats = ["%Y-%m", "%Y-%m-%d"]

    def clean_category(self):
        value = self.cleaned_data.get("category", "")
        if value.startswith("custom_"):
            try:
                custom_id = int(value.split("_", 1)[1])
                custom = CustomCategory.objects.get(id=custom_id, user=self.user)
            except (ValueError, CustomCategory.DoesNotExist):
                raise forms.ValidationError("Invalid custom category.")
            return custom.name
        return value

    def clean_alert_threshold(self):
        value = self.cleaned_data.get("alert_threshold")
        if value is None:
            return 80
        if not 1 <= value <= 100:
            raise forms.ValidationError("Enter a percentage between 1 and 100.")
        return value

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")
        if amount is not None and amount <= 0:
            raise forms.ValidationError("Budget must be greater than zero.")
        return amount
