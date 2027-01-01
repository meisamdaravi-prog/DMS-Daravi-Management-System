"""Audited lifecycle operations for company-defined roles.

All mutations are transactional and preserve role/assignment history.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from .access import has_permission
from .access_models import (
    AuditEvent, BranchMembership, CompanyMembership, Permission, Role,
    RoleAssignment, RolePermission,
)


def _require_role_manager(actor, company, permission_code):
    if not has_permission(actor, permission_code, company=company):
        raise PermissionDenied(f"Permission required: {permission_code}")


def _validate_permission_ceiling(actor, company, scope, permissions):
    branches = list(
        BranchMembership.objects.select_related("branch").filter(
            company_membership__user=actor,
            company_membership__company=company,
            company_membership__status=CompanyMembership.Status.ACTIVE,
            status=BranchMembership.Status.ACTIVE,
            branch__active=True,
            branch__company=company,
        )
    )
    for permission in permissions:
        if (
            not permission.is_active
            or not permission.is_assignable
            or permission.direct_grant_allowed
            or permission.scope != scope
        ):
            raise PermissionDenied("Permission is not assignable to this custom role.")
        if scope == Role.Scope.COMPANY:
            allowed = has_permission(actor, permission.code, company=company)
        else:
            allowed = any(
                has_permission(actor, permission.code, company=company, branch=item.branch)
                for item in branches
            )
        if not allowed:
            raise PermissionDenied(
                f"Custom role permission exceeds the actor's effective authority: {permission.code}"
            )


def update_custom_role(*, actor, role, name, permission_codes):
    """Replace a custom role's permission set without changing its scope or code."""
    from django.db import IntegrityError

    _require_role_manager(actor, role.company, "role.edit")
    codes = sorted(set(permission_codes))
    with transaction.atomic():
        locked = Role.objects.select_for_update().get(pk=role.pk, company=role.company)
        if locked.is_system:
            raise PermissionDenied("System roles cannot be edited.")
        if not locked.is_active:
            raise PermissionDenied("An inactive role cannot be edited.")
        permissions = list(Permission.objects.filter(code__in=codes, is_active=True))
        if len(permissions) != len(codes):
            raise PermissionDenied("Unknown or inactive permission.")
        _validate_permission_ceiling(actor, locked.company, locked.scope, permissions)
        before = {
            "name": locked.name,
            "permissions": list(locked.role_permissions.order_by("permission__code").values_list("permission__code", flat=True)),
        }
        clean_name = (name or "").strip()
        if not clean_name:
            raise PermissionDenied("Role name is required.")
        locked.name = clean_name
        locked.save(update_fields=("name", "updated_at"))
        RolePermission.objects.filter(role=locked).delete()
        RolePermission.objects.bulk_create([
            RolePermission(role=locked, permission=permission) for permission in permissions
        ])
        AuditEvent.objects.create(
            actor=actor, action="role.updated", target_type="role", target_id=str(locked.pk),
            scope_type="company", scope_id=str(locked.company_id),
            before=before, after={"name": locked.name, "permissions": codes},
        )
    return locked


def deactivate_custom_role(*, actor, role):
    """Deactivate a custom role and revoke all active assignments atomically."""
    _require_role_manager(actor, role.company, "role.deactivate")
    with transaction.atomic():
        locked = Role.objects.select_for_update().get(pk=role.pk, company=role.company)
        if locked.is_system:
            raise PermissionDenied("System roles cannot be deactivated.")
        if not locked.is_active:
            return False
        now = timezone.now()
        assignment_count = RoleAssignment.objects.filter(
            role=locked, revoked_at__isnull=True
        ).update(revoked_at=now, revoked_by=actor)
        locked.is_active = False
        locked.save(update_fields=("is_active", "updated_at"))
        AuditEvent.objects.create(
            actor=actor, action="role.deactivated", target_type="role", target_id=str(locked.pk),
            scope_type="company", scope_id=str(locked.company_id),
            before={"code": locked.code, "active_assignments": assignment_count},
            after={"is_active": False},
        )
    return True
