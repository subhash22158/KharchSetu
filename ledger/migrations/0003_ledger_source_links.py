from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("expenses", "0002_alter_expense_category_customcategory_and_more"),
        ("income", "0002_income_payment_app_income_payment_mode_and_more"),
        ("ledger", "0002_ledger_category_ledger_income_type_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="ledger",
            name="expense_record",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="ledger_entries", to="expenses.expense"),
        ),
        migrations.AddField(
            model_name="ledger",
            name="income_record",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="ledger_entries", to="income.income"),
        ),
    ]
