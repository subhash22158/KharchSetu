from django.db import migrations, models


def _normalize(value):
    import re
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def backfill(apps, schema_editor):
    """Non-destructive: only fills the two new columns. Legacy duplicate mobile
    numbers keep NULL in mobile_normalized (first account wins) so the unique
    constraint can never make this migration fail. No rows are deleted."""
    UserProfile = apps.get_model("accounts", "UserProfile")
    seen = set()
    for profile in UserProfile.objects.order_by("id"):
        norm = _normalize(profile.mobile)
        profile.user_code = f"KS{profile.user_id:06d}"
        if norm and norm not in seen:
            profile.mobile_normalized = norm
            seen.add(norm)
        profile.save(update_fields=["user_code", "mobile_normalized"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_passwordresetotp"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="user_code",
            field=models.CharField(blank=True, editable=False, max_length=12, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="mobile_normalized",
            field=models.CharField(blank=True, editable=False, max_length=15, null=True, unique=True),
        ),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
