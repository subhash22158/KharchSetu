from django.db import models
from django.contrib.auth.models import User


class Budget(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    month = models.DateField(help_text="Use the first day of the month.")
    category = models.CharField(max_length=100, blank=True, default="")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    alert_threshold = models.PositiveSmallIntegerField(
        default=80,
        help_text="Warn when spending reaches this percentage of the budget.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "month", "category"],
                name="unique_user_month_category_budget",
            )
        ]
        ordering = ["-month", "category"]

    @property
    def is_overall(self):
        return not self.category

    def __str__(self):
        label = self.category or "Overall"
        return f"{self.user.username} - {label} - {self.month:%B %Y}"
