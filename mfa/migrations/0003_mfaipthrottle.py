import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("mfa", "0002_user_and_platform_policy")]

    operations = [
        migrations.CreateModel(
            name="MFAIPThrottle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("bucket_key", models.CharField(max_length=64, unique=True)),
                ("action", models.CharField(max_length=24)),
                ("window_started_at", models.DateTimeField()),
                ("request_count", models.PositiveIntegerField(default=0)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "indexes": [models.Index(fields=["action", "window_started_at"], name="mfa_ip_throttle_cleanup_idx")],
            },
        ),
    ]
