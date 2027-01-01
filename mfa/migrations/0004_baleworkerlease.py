from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("mfa", "0002_user_and_platform_policy")]

    operations = [
        migrations.CreateModel(
            name="BaleWorkerLease",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("owner_token", models.CharField(blank=True, max_length=64)),
                ("lease_expires_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "constraints": [models.CheckConstraint(condition=models.Q(("id", 1)), name="mfa_bale_worker_lease_singleton")],
            },
        ),
    ]
