# Generated for the DMS MFA delivery foundation.
import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL), ("identity", "0003_branchpermissiongrant")]
    operations = [
        migrations.CreateModel(
            name="MFAChannelConfiguration",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("channel", models.CharField(choices=[("email", "Email"), ("bale", "Bale"), ("sms", "SMS")], max_length=12, unique=True)),
                ("is_enabled", models.BooleanField(default=False)),
                ("bot_username", models.CharField(blank=True, max_length=100)),
                ("encrypted_bot_token", models.BinaryField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="BaleUpdateCursor",
            fields=[("key", models.CharField(default="default", editable=False, max_length=30, primary_key=True, serialize=False)), ("next_offset", models.BigIntegerField(default=0)), ("updated_at", models.DateTimeField(auto_now=True))],
        ),
        migrations.CreateModel(
            name="BaleProcessedUpdate",
            fields=[("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("update_id", models.BigIntegerField(unique=True)), ("processed_at", models.DateTimeField(default=django.utils.timezone.now, editable=False))],
        ),
        migrations.CreateModel(
            name="UserDeliveryAddress",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("channel", models.CharField(choices=[("email", "Email"), ("bale", "Bale"), ("sms", "SMS")], max_length=12)),
                ("address", models.CharField(max_length=254)),
                ("is_verified", models.BooleanField(default=False)),
                ("is_active", models.BooleanField(default=True)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="mfa_delivery_addresses", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="OTPChallenge",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("purpose", models.CharField(max_length=40)),
                ("channel", models.CharField(choices=[("email", "Email"), ("bale", "Bale"), ("sms", "SMS")], max_length=12)),
                ("destination", models.CharField(max_length=254)),
                ("code_digest", models.CharField(max_length=64)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("consumed", "Consumed"), ("expired", "Expired"), ("locked", "Locked"), ("cancelled", "Cancelled")], default="pending", max_length=12)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("failed_attempts", models.PositiveSmallIntegerField(default=0)),
                ("send_count", models.PositiveSmallIntegerField(default=1)),
                ("binding_digest", models.CharField(blank=True, max_length=64)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="otp_challenges", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="BaleLinkRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("token_digest", models.CharField(max_length=64, unique=True)),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="bale_link_requests", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(model_name="userdeliveryaddress", constraint=models.UniqueConstraint(condition=models.Q(("is_active", True)), fields=("user", "channel"), name="mfa_user_active_channel_unique")),
        migrations.AddConstraint(model_name="userdeliveryaddress", constraint=models.UniqueConstraint(condition=models.Q(("is_active", True), ("is_verified", True)), fields=("channel", "address"), name="mfa_verified_destination_unique")),
        migrations.AddIndex(model_name="userdeliveryaddress", index=models.Index(fields=["channel", "address", "is_active"], name="mfa_destination_lookup_idx")),
        migrations.AddIndex(model_name="otpchallenge", index=models.Index(fields=["user", "purpose", "status", "created_at"], name="mfa_challenge_lookup_idx")),
        migrations.AddIndex(model_name="balelinkrequest", index=models.Index(fields=["user", "expires_at"], name="mfa_bale_link_expiry_idx")),
    ]
