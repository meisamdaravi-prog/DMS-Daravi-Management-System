# Initial identity migration. Keep this as the first migration for the custom
# user model; AUTH_USER_MODEL must not be switched after operational data exists.
import django.contrib.auth.models
import django.core.validators
import django.db.models.functions.text
import django.utils.timezone
from django.db import migrations, models

import identity.managers


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="User",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
                ("is_superuser", models.BooleanField(default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status")),
                ("username", models.CharField(db_index=True, max_length=150, validators=[django.core.validators.RegexValidator(message="Use ASCII letters, digits, and . _ @ + - only.", regex="^[a-zA-Z0-9_.@+-]{1,150}$")])),
                ("first_name", models.CharField(blank=True, max_length=150)),
                ("last_name", models.CharField(blank=True, max_length=150)),
                ("mobile", models.CharField(blank=True, max_length=16, validators=[django.core.validators.RegexValidator(message="Enter a mobile number in canonical E.164 format, for example +989121234567.", regex="^\\+[1-9][0-9]{7,14}$")])),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("is_staff", models.BooleanField(default=False, help_text="Grants access to Django's technical admin only; not a business role.")),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("groups", models.ManyToManyField(blank=True, help_text="The groups this user belongs to. A user will get all permissions granted to each of their groups.", related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups")),
                ("user_permissions", models.ManyToManyField(blank=True, help_text="Specific permissions for this user.", related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions")),
            ],
            options={
                "verbose_name": "user",
                "verbose_name_plural": "users",
            },
            managers=[("objects", identity.managers.UserManager())],
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(django.db.models.functions.text.Lower("username"), name="identity_user_username_ci_unique"),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(condition=models.Q(("mobile", ""), _negated=True), fields=("mobile",), name="identity_user_mobile_unique"),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(condition=models.Q(("username", ""), _negated=True), name="identity_user_username_not_blank"),
        ),
    ]
