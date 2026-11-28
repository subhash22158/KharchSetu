from django import forms
from django.core.exceptions import ValidationError

from .models import Expense, CustomCategory


class ExpenseForm(forms.ModelForm):

    class Meta:
        model = Expense

        fields = [
            "amount",
            "category",
            "payment_mode",
            "date",
            "description",
            "transaction_id",
            "payment_app",
            "receipt",
        ]

        widgets = {
            "amount": forms.NumberInput(
                attrs={
                    "placeholder": "Enter amount",
                    "step": "0.01"
                }
            ),

            "date": forms.DateInput(
                attrs={
                    "type": "date"
                }
            ),

            "description": forms.Textarea(
                attrs={
                    "placeholder": "Optional: add extra details",
                    "rows": 3
                }
            ),

            "transaction_id": forms.TextInput(
                attrs={
                    "placeholder": "Optional"
                }
            ),

            "payment_app": forms.TextInput(
                attrs={
                    "placeholder": "e.g. PhonePe, Google Pay, Paytm"
                }
            ),
        }

    def __init__(self, *args, user=None, **kwargs):

        super().__init__(*args, **kwargs)

        self.user = user

        categories = [
            ("Food", "Food"),
            ("Travel", "Travel"),
            ("Vehicle", "Vehicle"),
            ("Rent", "Rent"),
            ("Bills", "Bills"),
            ("Education", "Education"),
            ("Shopping", "Shopping"),
            ("Health", "Health"),
            ("Entertainment", "Entertainment"),
            ("Recharge", "Recharge"),
            ("Loan/EMI", "Loan/EMI"),
            ("Other", "Other"),
        ]

        if user:

            custom_categories = CustomCategory.objects.filter(
                user=user
            )

            for custom in custom_categories:

                categories.append(
                    (
                        f"custom_{custom.id}",
                        custom.name
                    )
                )

        self.fields["category"].widget = forms.Select(
            choices=categories
        )

    def clean_category(self):

        value = self.cleaned_data["category"]

        if value.startswith("custom_"):

            try:
                custom_id = int(
                    value.split("_", 1)[1]
                )

                custom = CustomCategory.objects.get(
                    id=custom_id,
                    user=self.user
                )

            except (
                ValueError,
                CustomCategory.DoesNotExist
            ):

                raise ValidationError(
                    "Invalid custom category."
                )

            self.selected_custom_category = custom

            return custom.name

        return value

    def clean_receipt(self):
        receipt = self.cleaned_data.get("receipt")
        if receipt:
            if receipt.size > 8 * 1024 * 1024:
                raise ValidationError("Receipt must be smaller than 8 MB.")
            content_type = getattr(receipt, "content_type", "")
            if content_type and content_type not in ["image/jpeg", "image/png", "image/webp"]:
                raise ValidationError("Please upload a JPG, PNG or WEBP receipt.")
        return receipt
