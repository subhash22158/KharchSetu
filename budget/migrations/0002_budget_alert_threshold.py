from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("budget", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="budget",
            name="alert_threshold",
            field=models.PositiveSmallIntegerField(
                default=80,
                help_text="Warn when spending reaches this percentage of the budget.",
            ),
        ),
    ]
