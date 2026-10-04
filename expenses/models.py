from django.db import models
from django.contrib.auth.models import User


class CustomCategory(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    name = models.CharField(
        max_length=100
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        unique_together = ("user", "name")

    def __str__(self):
        return self.name


class Expense(models.Model):

    EXPENSE_CATEGORIES = [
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

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    category = models.CharField(
        max_length=100
    )

    custom_category = models.ForeignKey(
        CustomCategory,
        on_delete=models.SET_NULL,
        blank=True,
        null=True
    )

    payment_mode = models.CharField(
        max_length=30,
        choices=[
            ("Cash", "Cash"),
            ("UPI", "UPI"),
            ("Card", "Card"),
            ("Bank Transfer", "Bank Transfer"),
            ("Other", "Other"),
        ]
    )

    date = models.DateField()

    description = models.TextField(
        blank=True
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True
    )

    payment_app = models.CharField(
        max_length=50,
        blank=True
    )

    receipt = models.ImageField(
        upload_to="receipts/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.user.username} - ₹{self.amount}"