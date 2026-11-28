from django.db import models
from django.contrib.auth.models import User


class Ledger(models.Model):

    TRANSACTION_TYPE = [
        ("Income", "Income"),
        ("Expense", "Expense"),
    ]

    PAYMENT_MODES = [
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
        ("Bank Transfer", "Bank Transfer"),
        ("Other", "Other"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    income_record = models.ForeignKey(
        "income.Income",
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name="ledger_entries",
    )

    expense_record = models.ForeignKey(
        "expenses.Expense",
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name="ledger_entries",
    )

    transaction_type = models.CharField(
        max_length=10,
        choices=TRANSACTION_TYPE
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    date = models.DateField()

    description = models.CharField(
        max_length=255,
        blank=True
    )

    # Detailed transaction information
    category = models.CharField(
        max_length=100,
        blank=True
    )

    income_type = models.CharField(
        max_length=50,
        blank=True
    )

    payment_mode = models.CharField(
        max_length=30,
        choices=PAYMENT_MODES,
        blank=True
    )

    payment_app = models.CharField(
        max_length=50,
        blank=True
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True
    )

    receipt = models.ImageField(
        upload_to="ledger_receipts/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return (
            f"{self.user.username} - "
            f"{self.transaction_type} - "
            f"₹{self.amount}"
        )