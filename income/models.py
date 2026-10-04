from django.db import models
from django.contrib.auth.models import User


class Income(models.Model):

    INCOME_TYPES = [
        ("Salary", "Salary"),
        ("Freelance", "Freelance"),
        ("Pocket Money", "Pocket Money"),
        ("Business", "Business"),
        ("Other", "Other"),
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

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    income_type = models.CharField(
        max_length=50,
        choices=INCOME_TYPES
    )

    date = models.DateField()

    description = models.TextField(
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

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.user.username} - ₹{self.amount}"