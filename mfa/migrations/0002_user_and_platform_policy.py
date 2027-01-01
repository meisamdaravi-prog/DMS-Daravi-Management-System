import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def seed_mfa_defaults(apps, schema_editor):
    ChannelConfig = apps.get_model("mfa", "MFAChannelConfiguration")
    PlatformPolicy = apps.get_model("mfa", "MFAPlatformPolicy")
    for channel in ("email", "bale", "sms"):
        ChannelConfig.objects.get_or_create(channel=channel, defaults={"is_enabled": False})
    PlatformPolicy.objects.get_or_create(pk=1, defaults={"require_mfa": False})


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [("mfa", "0001_initial"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="MFAPlatformPolicy",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("require_mfa", models.BooleanField(default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [models.CheckConstraint(condition=models.Q(("id", 1)), name="mfa_platform_policy_singleton")]},
        ),
        migrations.CreateModel(
            name="UserMFASettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("is_enabled", models.BooleanField(default=False)),
                ("preferred_channel", models.CharField(choices=[("email", "Email"), ("bale", "Bale"), ("sms", "SMS")], default="email", max_length=12)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="mfa_settings", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.RunPython(seed_mfa_defaults, noop_reverse),
    ]
