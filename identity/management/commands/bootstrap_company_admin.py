import getpass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from accounting.models import Company
from identity.access_models import (
    AuditEvent,
    BootstrapRecord,
    BranchMembership,
    CompanyMembership,
    CompanySingleton,
    Permission,
    PlatformPermissionGrant,
    Role,
    RoleAssignment,
)
from identity.catalog import ROLE_SCOPES
from ._safety import is_disposable_test_database


class Command(BaseCommand):
    help = "Create the first company_admin after Platform authorization."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--platform-actor", required=True)
        parser.add_argument("--operator-reference", required=True)
        parser.add_argument("--confirm-production", action="store_true")

    def handle(self, *args, **options):
        if not settings.DEBUG and not is_disposable_test_database() and not options["confirm_production"]:
            raise CommandError("Refusing a non-test database without --confirm-production.")

        User = get_user_model()
        actor = User.objects.filter(username__iexact=options["platform_actor"].strip(), is_active=True).first()
        if actor is None or not PlatformPermissionGrant.objects.filter(
            user=actor, permission__code="platform.company_admin.bootstrap", revoked_at__isnull=True
        ).exists():
            raise CommandError("An active Platform actor with bootstrap permission is required.")

        username = options["username"].strip()
        operator = options["operator_reference"].strip()
        if not username or not operator or len(operator) > 120:
            raise CommandError("A valid target username and operator reference are required.")
        if User.objects.filter(username__iexact=username).exists():
            raise CommandError("Target User already exists. Existing identities are never claimed by Bootstrap.")

        companies = list(Company.objects.all()[:2])
        if len(companies) != 1:
            raise CommandError("Exactly one existing Company is required; Bootstrap will not create or merge companies.")
        company = companies[0]
        role = Role.objects.filter(company=company, code="company_admin", scope=ROLE_SCOPES["company_admin"], is_system=True, is_active=True).first()
        if role is None:
            raise CommandError("The immutable company_admin role is not seeded.")

        password = getpass.getpass("Initial password: ")
        confirmation = getpass.getpass("Confirm initial password: ")
        if password != confirmation:
            raise CommandError("Password confirmation does not match.")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc

        typed_confirmation = input(f"Create the first company_admin for Company #{company.pk} and username {username}? Type YES: ").strip()
        if typed_confirmation != "YES":
            raise CommandError("Confirmation did not match; no changes made.")

        try:
            with transaction.atomic():
                if connection.vendor == "postgresql":
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [741852964])
                company = Company.objects.select_for_update().get(pk=company.pk)
                singleton, created = CompanySingleton.objects.get_or_create(
                    pk=1, defaults={"company": company}
                )
                if singleton.company_id != company.pk:
                    raise CommandError("Company singleton points to a different Company.")
                if BootstrapRecord.objects.filter(company=company).exists():
                    raise CommandError("Company has already been bootstrapped.")
                if RoleAssignment.objects.filter(
                    company_membership__company=company,
                    role__code="company_admin",
                    revoked_at__isnull=True,
                ).exists():
                    raise CommandError("An active company_admin assignment already exists.")
                if User.objects.filter(username__iexact=username).exists():
                    raise CommandError("Target User was created concurrently.")

                user = User.objects.create_user(
                    username=username,
                    password=password,
                    is_active=True,
                    is_staff=False,
                    is_superuser=False,
                    force_password_change=True,
                )
                membership = CompanyMembership.objects.create(
                    user=user, company=company, status=CompanyMembership.Status.ACTIVE, joined_at=timezone.now()
                )
                RoleAssignment.objects.create(
                    company_membership=membership, role=role, assigned_by=actor
                )
                BootstrapRecord.objects.create(
                    company=company,
                    user=user,
                    initiated_by=actor,
                    catalog_version="phase1-v1",
                )
                AuditEvent.objects.create(
                    actor=actor,
                    action="company.admin.bootstrapped",
                    target_type="user",
                    target_id=str(user.pk),
                    scope_type="company",
                    scope_id=str(company.pk),
                    after={"username": user.username, "role": role.code, "force_password_change": True},
                )
        except IntegrityError as exc:
            raise CommandError("Bootstrap conflicted with another execution; no partial data was committed.") from exc

        self.stdout.write(self.style.SUCCESS(f"Initial company_admin created for Company #{company.pk}."))
