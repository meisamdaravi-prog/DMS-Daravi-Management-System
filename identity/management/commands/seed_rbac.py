from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from accounting.models import Company
from identity.access_models import Permission, Role, RolePermission
from identity.catalog import PERMISSION_CATALOG, ROLE_GRANTS, ROLE_SCOPES
from ._safety import is_disposable_test_database


class Command(BaseCommand):
    help = "Seed the versioned Phase 1 Permission catalog and immutable base roles."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Apply the versioned catalog.")
        parser.add_argument("--confirm-production", action="store_true")

    def handle(self, *args, **options):
        if not options["apply"]:
            raise CommandError("No changes made. Re-run with --apply after reviewing the target database.")
        if not settings.DEBUG and not is_disposable_test_database() and not options["confirm_production"]:
            raise CommandError("Refusing to seed a non-test database without --confirm-production.")

        companies = list(Company.objects.all()[:2])
        if len(companies) != 1:
            raise CommandError("Exactly one Company record is required; no company data was changed.")
        company = companies[0]

        with transaction.atomic():
            permissions = {}
            for code, scope, assignable, direct_grant_allowed, delegable in PERMISSION_CATALOG:
                permission, _ = Permission.objects.update_or_create(
                    code=code,
                    defaults={
                        "name": code.replace(".", " ").replace("_", " ").title(),
                        "scope": scope,
                        "description": f"Phase 1 permission: {code}",
                        "is_assignable": assignable,
                        "direct_grant_allowed": direct_grant_allowed,
                        "is_delegable": delegable,
                        "is_active": True,
                    },
                )
                permissions[code] = permission

            for code, grants in ROLE_GRANTS.items():
                scope = ROLE_SCOPES[code]
                role = Role.objects.filter(company=company, code=code).first()
                if role and not role.is_system:
                    raise CommandError(f"Refusing to replace non-system role {code}.")
                if role is None:
                    role = Role.objects.create(
                        company=company, code=code, name=code.replace("_", " ").title(),
                        scope=scope, is_system=True, is_active=True,
                    )
                else:
                    role.name = code.replace("_", " ").title()
                    role.scope = scope
                    role.is_system = True
                    role.is_active = True
                    role.save(update_fields=("name", "scope", "is_system", "is_active", "updated_at"))

                RolePermission.objects.filter(role=role).delete()
                RolePermission.objects.bulk_create(
                    [RolePermission(role=role, permission=permissions[permission_code]) for permission_code in sorted(grants)]
                )

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(permissions)} permissions and {len(ROLE_GRANTS)} system roles for Company #{company.pk}."
        ))
