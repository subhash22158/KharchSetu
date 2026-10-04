from django import forms

from .models import Income


class IncomeForm(forms.ModelForm):

    class Meta:
        model = Income

        fields = [
            "amount",
            "income_type",
            "date",
            "payment_mode",
            "payment_app",
            "transaction_id",
            "description",
        ]

        widgets = {
            "amount": forms.NumberInput(
                attrs={
                    "placeholder": "Enter income amount",
                    "step": "0.01"
                }
            ),

            "date": forms.DateInput(
                attrs={
                    "type": "date"
                }
            ),

            "payment_app": forms.TextInput(
                attrs={
                    "placeholder": "e.g. PhonePe, Google Pay, Paytm"
                }
            ),

            "transaction_id": forms.TextInput(
                attrs={
                    "placeholder": "Optional"
                }
            ),

            "description": forms.Textarea(
                attrs={
                    "placeholder": "Optional: add extra details",
                    "rows": 3
                }
            ),
        }