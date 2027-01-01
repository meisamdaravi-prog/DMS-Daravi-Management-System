import getpass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from identity.access_models import AuditEvent, Permission, PlatformPermissionGrant
from ._safety import is_disposable_test_database


class Command(BaseCommand):
    help = "Provision the first Platform Senior Admin through a trusted operator-only process."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--operator-reference", required=True)
        parser.add_argument("--confirm-production", action="store_true")

    def handle(self, *args, **options):
        if not settings.DEBUG and not is_disposable_test_database() and not options["confirm_production"]:
            raise CommandError("Refusing a non-test database without --confirm-production.")

        username = options["username"].strip()
        operator = options["operator_reference"].strip()
        if not username or not operator or len(operator) > 120:
            raise CommandError("A valid username and operator reference are required.")

        User = get_user_model()
        user = User.objects.filter(username__iexact=username).first()
        if user is None or not user.is_active:
            raise CommandError("The selected active User must already exist; this command never creates identities.")
        if PlatformPermissionGrant.objects.filter(
            permission__code="platform.company_admin.bootstrap", revoked_at__isnull=True
        ).exists():
            raise CommandError("A Platform Senior Admin is already provisioned; use the audited delegation process.")

        confirmation = input(f"Provision the first Platform Senior Admin for {user.username}? Type YES: ").strip()
        if confirmation != "YES":
            raise CommandError("Confirmation did not match; no changes made.")

        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(%s)", [741852963])
            if PlatformPermissionGrant.objects.filter(
                permission__code="platform.company_admin.bootstrap", revoked_at__isnull=True
            ).exists():
                raise CommandError("A Platform Senior Admin was provisioned concurrently.")

            permissions = list(Permission.objects.filter(scope=Permission.Scope.PLATFORM, is_active=True))
            expected = {
                "platform.permission.delegate",
                "platform.company_admin.bootstrap",
                "platform.company_admin.manage",
                "platform.aggregate_report.grant",
                "platform.security_policy.manage",
                "platform.mfa.account.manage",
                "platform.account_recovery.manage",
            }
            if {permission.code for permission in permissions} != expected:
                raise CommandError("Platform permission catalog is missing or has unexpected entries.")

            for permission in permissions:
                PlatformPermissionGrant.objects.create(
                    user=user,
                    permission=permission,
                    grantor_reference=operator,
                )
            AuditEvent.objects.create(
                actor=None,
                actor_type="deployment_operator",
                actor_reference=operator,
                action="platform.senior_admin.bootstrapped",
                target_type="user",
                target_id=str(user.pk),
                scope_type="platform",
                after={"username": user.username, "permissions": sorted(expected)},
            )
        self.stdout.write(self.style.SUCCESS(f"Platform Senior Admin provisioned for {user.username}."))
