from dataclasses import dataclass
from typing import Literal

from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum, F, Q
from django.utils import timezone

from accounting.models import Attachment, DocumentEvent, FinancialDocument, Journal
from .access_models import (
    BranchMembership,
    BranchPermissionGrant,
    CompanyMembership,
    CompanyPermissionGrant,
    Permission,
    PlatformPermissionGrant,
    Role,
    RoleAssignment,
    RolePermission,
)


@dataclass(frozen=True)
class ActiveContext:
    user: object
    company: object
    company_membership: CompanyMembership
    branch: object | None = None
    branch_membership: BranchMembership | None = None
    scope: Literal["company", "branch", "company_aggregate"] = "company"


def request_active_branch(request):
    """Return the enforced request branch; allow legacy unscoped preview only when enforcement is explicitly disabled."""
    context = getattr(request, "active_context", None)
    if context is not None and context.scope == "branch":
        return context.branch
    from django.conf import settings
    if not getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True):
        return None
    raise PermissionDenied("An enforced active branch context is required.")


def _authenticated_active(user):
    return bool(user and getattr(user, "is_authenticated", False) and getattr(user, "is_active", False))

def actor_reference_for_user(user):
    """Stable non-secret actor reference; legacy anonymous preview is test-only."""
    if _authenticated_active(user):
        return f"user:{user.pk}"
    from django.conf import settings
    if not getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True):
        return "local-preview"
    raise PermissionDenied("An active authenticated actor is required.")


def active_company_membership(user, company=None):
    if not _authenticated_active(user):
        return None
    qs = CompanyMembership.objects.select_related("company").filter(
        user=user, status=CompanyMembership.Status.ACTIVE
    )
    if company is not None:
        qs = qs.filter(company=company)
    rows = list(qs[:2])
    return rows[0] if len(rows) == 1 else None


def resolve_active_context(user, branch_id=None, *, allow_company_scope=True):
    """Resolve context only from active database memberships; never trust posted company ids."""
    if not _authenticated_active(user):
        raise PermissionDenied("An active authenticated user is required.")

    memberships = list(
        CompanyMembership.objects.select_related("company").filter(
            user=user, status=CompanyMembership.Status.ACTIVE
        )[:2]
    )
    if len(memberships) != 1:
        raise PermissionDenied("An active company membership is required.")
    membership = memberships[0]

    if branch_id is not None:
        branch_membership = (
            BranchMembership.objects.select_related("branch", "company_membership__company")
            .filter(
                branch_id=branch_id,
                company_membership=membership,
                company_membership__status=CompanyMembership.Status.ACTIVE,
                status=BranchMembership.Status.ACTIVE,
                branch__active=True,
                branch__company=membership.company,
            )
            .first()
        )
        if branch_membership is None:
            raise PermissionDenied("The selected branch is not available to this user.")
        return ActiveContext(
            user=user,
            company=membership.company,
            company_membership=membership,
            branch=branch_membership.branch,
            branch_membership=branch_membership,
            scope="branch",
        )

    if not allow_company_scope:
        raise PermissionDenied("A valid branch context is required.")
    has_company_role = RoleAssignment.objects.filter(
        company_membership=membership,
        branch_membership__isnull=True,
        revoked_at__isnull=True,
        role__scope=Role.Scope.COMPANY,
        role__company_id=F("company_membership__company_id"),
        role__is_active=True,
    ).exists()
    if not has_company_role:
        raise PermissionDenied("A company-scoped role is required.")
    return ActiveContext(
        user=user,
        company=membership.company,
        company_membership=membership,
        scope="company",
    )



def resolve_company_aggregate_context(user):
    """Resolve a company aggregate context only for an explicitly granted member."""
    if not _authenticated_active(user):
        raise PermissionDenied("An active authenticated user is required.")
    memberships = list(
        CompanyMembership.objects.select_related("company").filter(
            user=user, status=CompanyMembership.Status.ACTIVE
        )[:2]
    )
    if len(memberships) != 1:
        raise PermissionDenied("An active company membership is required.")
    membership = memberships[0]
    if not has_permission(user, "report.company_aggregate", company=membership.company):
        raise PermissionDenied("Company aggregate reporting is not granted.")
    return ActiveContext(
        user=user,
        company=membership.company,
        company_membership=membership,
        scope="company_aggregate",
    )


def _role_permission_exists(user, permission, *, company=None, branch=None):
    qs = RoleAssignment.objects.filter(
        company_membership__user=user,
        company_membership__status=CompanyMembership.Status.ACTIVE,
        company_membership__company__isnull=False,
        role__is_active=True,
        role__company_id=F("company_membership__company_id"),
        role__role_permissions__permission=permission,
        role__role_permissions__permission__is_active=True,
        revoked_at__isnull=True,
    )
    if company is not None:
        qs = qs.filter(company_membership__company=company)
    if permission.scope == Permission.Scope.COMPANY:
        qs = qs.filter(role__scope=Role.Scope.COMPANY, branch_membership__isnull=True)
    elif permission.scope == Permission.Scope.BRANCH:
        if branch is None:
            return False
        qs = qs.filter(
            role__scope=Role.Scope.BRANCH,
            branch_membership__branch=branch,
            branch_membership__status=BranchMembership.Status.ACTIVE,
            branch_membership__branch__active=True,
            branch_membership__company_membership__status=CompanyMembership.Status.ACTIVE,
            branch_membership__branch__company_id=F("company_membership__company_id"),
            branch_membership__company_membership_id=F("company_membership_id"),
        )
    return qs.exists()


def has_permission(user, code, *, company=None, branch=None):
    """Deny by default. Django staff/superuser flags never bypass business RBAC."""
    if not _authenticated_active(user):
        return False
    permission = Permission.objects.filter(code=code, is_active=True).first()
    if permission is None:
        return False

    if permission.scope == Permission.Scope.PLATFORM:
        now = timezone.now()
        return PlatformPermissionGrant.objects.filter(
            user=user, permission=permission, revoked_at__isnull=True
        ).filter(
            Q(delegation__isnull=True)
            | Q(delegation__revoked_at__isnull=True, delegation__expires_at__isnull=True)
            | Q(delegation__revoked_at__isnull=True, delegation__expires_at__gt=now)
        ).exists()

    if permission.scope == Permission.Scope.COMPANY:
        if company is None:
            memberships = list(
                CompanyMembership.objects.filter(user=user, status=CompanyMembership.Status.ACTIVE)[:2]
            )
            if len(memberships) != 1:
                return False
            company = memberships[0].company
        membership = CompanyMembership.objects.filter(
            user=user, company=company, status=CompanyMembership.Status.ACTIVE
        ).first()
        if membership is None:
            return False
        direct_grant = CompanyPermissionGrant.objects.filter(
            company_membership=membership, permission=permission, revoked_at__isnull=True
        ).exists()
        role_grant = _role_permission_exists(user, permission, company=company)
        if role_grant:
            return True
        if not direct_grant:
            return False
        if permission.code == "report.company_aggregate":
            return RoleAssignment.objects.filter(
                company_membership=membership,
                role__code="accountant",
                role__scope=Role.Scope.BRANCH,
                role__is_active=True,
                branch_membership__company_membership=membership,
                branch_membership__status=BranchMembership.Status.ACTIVE,
                branch_membership__branch__active=True,
                branch_membership__branch__company_id=membership.company_id,
                revoked_at__isnull=True,
            ).exists()
        return True

    if permission.scope == Permission.Scope.BRANCH:
        if branch is None:
            return False
        if company is not None and branch.company_id != company.pk:
            return False
        direct_grant = BranchPermissionGrant.objects.filter(
            branch_membership__company_membership__user=user,
            branch_membership__company_membership__status=CompanyMembership.Status.ACTIVE,
            branch_membership__status=BranchMembership.Status.ACTIVE,
            branch_membership__branch=branch,
            branch_membership__branch__active=True,
            branch_membership__branch__company_id=F("branch_membership__company_membership__company_id"),
            permission=permission,
            revoked_at__isnull=True,
        ).exists()
        return direct_grant or _role_permission_exists(user, permission, company=branch.company, branch=branch)

    return False


def require_permission(user, code, *, company=None, branch=None):
    if not has_permission(user, code, company=company, branch=branch):
        raise PermissionDenied(f"Permission required: {code}")
    return True


def visible_journals(context):
    if context.scope != "branch" or context.branch is None:
        return Journal.objects.none()
    return Journal.objects.filter(branch=context.branch)


def visible_documents(context):
    if context.scope != "branch" or context.branch is None:
        return FinancialDocument.objects.none()
    return FinancialDocument.objects.filter(branch=context.branch)


def visible_attachments(context):
    if context.scope != "branch" or context.branch is None:
        return Attachment.objects.none()
    document_ids = visible_documents(context).values("pk")
    journal_ids = visible_journals(context).values("pk")
    return Attachment.objects.filter(
        (
            models_q_object("financialdocument", document_ids)
            | models_q_object("operation", document_ids)
            | models_q_object("sale", document_ids)
            | models_q_object("purchase", document_ids)
            | models_q_object("receipt", document_ids)
            | models_q_object("payment", document_ids)
            | models_q_object("expense", document_ids)
        )
        | models_q_object("journal", journal_ids)
    )


def visible_events(context):
    if context.scope != "branch" or context.branch is None:
        return DocumentEvent.objects.none()
    document_ids = visible_documents(context).values("pk")
    journal_ids = visible_journals(context).values("pk")
    return DocumentEvent.objects.filter(
        (
            models_q_object("financialdocument", document_ids)
            | models_q_object("operation", document_ids)
            | models_q_object("sale", document_ids)
            | models_q_object("purchase", document_ids)
            | models_q_object("receipt", document_ids)
            | models_q_object("payment", document_ids)
            | models_q_object("expense", document_ids)
        )
        | models_q_object("journal", journal_ids)
    )


def models_q_object(object_type, ids):
    from django.db.models import Q
    return Q(object_type__iexact=object_type, object_id__in=ids)


def grant_branch_permission(*, actor, branch_membership, permission_code):
    from django.db import transaction
    from .access_models import AuditEvent, BranchPermissionGrant

    if not has_permission(actor, "invoice.sales.edit.grant", company=branch_membership.branch.company):
        raise PermissionDenied("Company administrator permission is required to grant sales invoice editing.")
    if actor.pk == branch_membership.company_membership.user_id:
        raise PermissionDenied("Self-grant of sensitive invoice editing is prohibited.")
    if (
        branch_membership.status != BranchMembership.Status.ACTIVE
        or branch_membership.company_membership.status != CompanyMembership.Status.ACTIVE
        or not branch_membership.branch.active
        or branch_membership.branch.company_id != branch_membership.company_membership.company_id
    ):
        raise PermissionDenied("An active matching branch membership is required.")
    permission = Permission.objects.filter(
        code=permission_code,
        scope=Permission.Scope.BRANCH,
        direct_grant_allowed=True,
        is_active=True,
    ).first()
    if permission is None or permission.code != "invoice.sales.edit":
        raise PermissionDenied("Only the approved direct branch permission can be granted.")
    with transaction.atomic():
        grant = BranchPermissionGrant.objects.create(
            branch_membership=branch_membership, permission=permission, granted_by=actor
        )
        AuditEvent.objects.create(
            actor=actor,
            action="branch.permission.granted",
            target_type="branch_permission_grant",
            target_id=str(grant.pk),
            scope_type="branch",
            scope_id=str(branch_membership.branch_id),
            after={"user_id": branch_membership.company_membership.user_id, "permission": permission.code},
        )
    return grant


def revoke_branch_permission(*, actor, grant):
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, BranchPermissionGrant

    branch = grant.branch_membership.branch
    if not has_permission(actor, "invoice.sales.edit.grant", company=branch.company):
        raise PermissionDenied("Company administrator permission is required to revoke sales invoice editing.")
    with transaction.atomic():
        grant = BranchPermissionGrant.objects.select_for_update().get(pk=grant.pk)
        if grant.revoked_at:
            return False
        grant.revoked_at = timezone.now()
        grant.revoked_by = actor
        grant.save(update_fields=("revoked_at", "revoked_by"))
        AuditEvent.objects.create(
            actor=actor,
            action="branch.permission.revoked",
            target_type="branch_permission_grant",
            target_id=str(grant.pk),
            scope_type="branch",
            scope_id=str(branch.pk),
            before={"user_id": grant.branch_membership.company_membership.user_id, "permission": grant.permission.code},
        )
    return True


def company_aggregate_report(user, company):
    """Return aggregate-only rows; never return cross-branch document instances."""
    require_permission(user, "report.company_aggregate", company=company)
    return list(
        FinancialDocument.objects.filter(branch__company=company, status="registered")
        .values("kind")
        .annotate(document_count=Count("pk"), total_amount=Sum("total"))
        .order_by("kind")
    )



def grant_company_aggregate(*, actor, company_membership):
    from django.db import transaction
    from .access_models import AuditEvent, CompanyPermissionGrant

    if not has_permission(actor, "platform.aggregate_report.grant"):
        raise PermissionDenied("Platform permission is required.")
    if company_membership.status != CompanyMembership.Status.ACTIVE:
        raise PermissionDenied("An active company membership is required.")
    eligible_accountant = RoleAssignment.objects.filter(
        company_membership=company_membership,
        branch_membership__company_membership=company_membership,
        branch_membership__status=BranchMembership.Status.ACTIVE,
        branch_membership__branch__active=True,
        branch_membership__branch__company_id=company_membership.company_id,
        role__code="accountant",
        role__scope=Role.Scope.BRANCH,
        role__is_active=True,
        revoked_at__isnull=True,
    ).exists()
    if not eligible_accountant:
        raise PermissionDenied("Aggregate reporting may be granted only to an active accountant.")
    permission = Permission.objects.filter(
        code="report.company_aggregate",
        scope=Permission.Scope.COMPANY,
        direct_grant_allowed=True,
        is_active=True,
    ).first()
    if permission is None:
        raise PermissionDenied("Aggregate-report permission is not configured.")
    with transaction.atomic():
        grant, created = CompanyPermissionGrant.objects.get_or_create(
            company_membership=company_membership,
            permission=permission,
            revoked_at__isnull=True,
            defaults={"granted_by": actor},
        )
        if created:
            AuditEvent.objects.create(
                actor=actor,
                action="company.aggregate_report.granted",
                target_type="company_permission_grant",
                target_id=str(grant.pk),
                scope_type="company",
                scope_id=str(company_membership.company_id),
                after={"user_id": company_membership.user_id, "permission": permission.code},
            )
    return grant


def revoke_company_aggregate(*, actor, company_membership):
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, CompanyPermissionGrant

    if not has_permission(actor, "platform.aggregate_report.grant"):
        raise PermissionDenied("Platform permission is required.")
    with transaction.atomic():
        grant = CompanyPermissionGrant.objects.select_for_update().filter(
            company_membership=company_membership,
            permission__code="report.company_aggregate",
            revoked_at__isnull=True,
        ).first()
        if grant is None:
            return False
        grant.revoked_at = timezone.now()
        grant.revoked_by = actor
        grant.save(update_fields=("revoked_at", "revoked_by"))
        AuditEvent.objects.create(
            actor=actor,
            action="company.aggregate_report.revoked",
            target_type="company_permission_grant",
            target_id=str(grant.pk),
            scope_type="company",
            scope_id=str(company_membership.company_id),
            before={"user_id": company_membership.user_id, "permission": "report.company_aggregate"},
        )
    return True


def create_custom_role(*, actor, company, code, name, scope, permission_codes):
    from django.db import transaction
    from .access_models import AuditEvent, Permission, Role, RolePermission

    require_permission(actor, "role.create", company=company)
    if scope not in (Role.Scope.COMPANY, Role.Scope.BRANCH):
        raise PermissionDenied("Invalid role scope.")
    codes = sorted(set(permission_codes))
    permissions = list(Permission.objects.filter(code__in=codes, is_active=True))
    if len(permissions) != len(codes):
        raise PermissionDenied("Unknown or inactive permission.")
    actor_branches = list(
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
        if permission.scope != scope or not permission.is_assignable or permission.direct_grant_allowed:
            raise PermissionDenied("Permission is not delegable into this custom role.")
        if scope == Role.Scope.COMPANY:
            within_actor_ceiling = has_permission(actor, permission.code, company=company)
        else:
            within_actor_ceiling = any(
                has_permission(actor, permission.code, company=company, branch=membership.branch)
                for membership in actor_branches
            )
        if not within_actor_ceiling:
            raise PermissionDenied(
                f"Custom role permission exceeds the actor's effective authority: {permission.code}"
            )
    with transaction.atomic():
        role = Role.objects.create(company=company, code=code, name=name, scope=scope, created_by=actor)
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=permission) for permission in permissions]
        )
        AuditEvent.objects.create(
            actor=actor,
            action="role.created",
            target_type="role",
            target_id=str(role.pk),
            scope_type="company",
            scope_id=str(company.pk),
            after={"code": code, "scope": scope, "permissions": codes},
        )
    return role


def assign_role(*, actor, company_membership, role, branch_membership=None):
    from django.db import transaction
    from .access_models import AuditEvent

    if not has_permission(actor, "role.assign", company=company_membership.company):
        raise PermissionDenied("Role assignment is not permitted.")
    if actor.pk == company_membership.user_id:
        raise PermissionDenied("Self-assignment is prohibited.")
    if role.company_id != company_membership.company_id or not role.is_active:
        raise PermissionDenied("Role is not valid for this company.")
    if role.code == "company_admin":
        raise PermissionDenied("Company administrator assignment is Platform-controlled.")
    if not company_membership.user.is_active or company_membership.status != CompanyMembership.Status.ACTIVE:
        raise PermissionDenied("An active target user and company membership are required.")
    if not role.is_system:
        custom_permissions = list(role.role_permissions.select_related("permission").all())
        if any(
            not item.permission.is_active or not item.permission.is_assignable
            or item.permission.direct_grant_allowed or item.permission.scope != role.scope
            for item in custom_permissions
        ):
            raise PermissionDenied("Custom role exceeds the delegable permission ceiling.")
    if role.scope == Role.Scope.BRANCH:
        if branch_membership is None or branch_membership.company_membership_id != company_membership.pk:
            raise PermissionDenied("A matching active branch membership is required.")
        if (branch_membership.status != BranchMembership.Status.ACTIVE or not branch_membership.branch.active
                or branch_membership.branch.company_id != company_membership.company_id):
            raise PermissionDenied("Branch membership is inactive.")
    elif branch_membership is not None:
        raise PermissionDenied("Company roles cannot be assigned to a branch membership.")

    if not role.is_system:
        for item in custom_permissions:
            if role.scope == Role.Scope.COMPANY:
                within_actor_ceiling = has_permission(
                    actor, item.permission.code, company=company_membership.company
                )
            else:
                within_actor_ceiling = has_permission(
                    actor, item.permission.code,
                    company=company_membership.company,
                    branch=branch_membership.branch,
                )
            if not within_actor_ceiling:
                raise PermissionDenied(
                    f"Custom role assignment exceeds the actor's effective authority: {item.permission.code}"
                )

    with transaction.atomic():
        assignment = RoleAssignment.objects.create(
            company_membership=company_membership,
            branch_membership=branch_membership,
            role=role,
            assigned_by=actor,
        )
        AuditEvent.objects.create(
            actor=actor,
            action="role.assigned",
            target_type="role_assignment",
            target_id=str(assignment.pk),
            scope_type=role.scope,
            scope_id=str(branch_membership.branch_id if branch_membership else company_membership.company_id),
            after={"role": role.code, "user_id": company_membership.user_id},
        )
    return assignment


def delegate_platform_permission(*, delegator, delegate, permission_code, expires_at=None):
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, PlatformDelegation, PlatformPermissionGrant

    if not getattr(delegator, "is_active", False) or not getattr(delegate, "is_active", False):
        raise PermissionDenied("Active users are required for Platform delegation.")
    if delegator.pk == delegate.pk:
        raise PermissionDenied("Platform permissions cannot be delegated to oneself.")
    if not has_permission(delegator, "platform.permission.delegate"):
        raise PermissionDenied("Explicit Platform delegation authority is required.")
    if not has_permission(delegator, permission_code):
        raise PermissionDenied("Delegator does not hold the requested Platform permission.")
    permission = Permission.objects.filter(
        code=permission_code,
        scope=Permission.Scope.PLATFORM,
        is_active=True,
        is_delegable=True,
    ).first()
    if permission is None:
        raise PermissionDenied("This Platform permission is not delegable.")
    if expires_at is not None and expires_at <= timezone.now():
        raise PermissionDenied("Platform delegation expiry must be in the future.")

    with transaction.atomic():
        grant = PlatformPermissionGrant.objects.create(
            user=delegate, permission=permission, granted_by=delegator
        )
        delegation = PlatformDelegation.objects.create(
            delegator=delegator, delegate=delegate, permission=permission,
            grant=grant, expires_at=expires_at,
        )
        AuditEvent.objects.create(
            actor=delegator,
            action="platform.permission.delegated",
            target_type="platform_delegation",
            target_id=str(delegation.pk),
            scope_type="platform",
            after={"delegate_id": delegate.pk, "permission": permission_code},
        )
    return delegation


def revoke_platform_delegation(*, actor, delegation):
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, PlatformDelegation

    if not getattr(actor, "is_active", False) or not (
        has_permission(actor, "platform.permission.delegate") or actor.pk == delegation.delegator_id
    ):
        raise PermissionDenied("Platform delegation management is not permitted.")
    with transaction.atomic():
        delegation = PlatformDelegation.objects.select_for_update().select_related("grant").get(pk=delegation.pk)
        if delegation.revoked_at:
            return False
        now = timezone.now()
        delegation.revoked_at = now
        delegation.revoked_by = actor
        delegation.save(update_fields=("revoked_at", "revoked_by"))
        delegation.grant.revoked_at = now
        delegation.grant.revoked_by = actor
        delegation.grant.save(update_fields=("revoked_at", "revoked_by"))
        AuditEvent.objects.create(
            actor=actor,
            action="platform.permission.delegation_revoked",
            target_type="platform_delegation",
            target_id=str(delegation.pk),
            scope_type="platform",
            before={"delegate_id": delegation.delegate_id, "permission": delegation.permission.code},
        )
    return True



def _normalize_invitation_identifier(identifier_type, value):
    value = (value or "").strip()
    if identifier_type == "email":
        return value.casefold()
    if identifier_type == "mobile":
        return "".join(character for character in value if character.isdigit())
    raise PermissionDenied("Unsupported invitation identifier type.")


def create_membership_invitation(*, actor, company, identifier_type, identifier, branch=None, lifetime_hours=72):
    import hashlib
    import secrets
    from datetime import timedelta
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, MembershipInvitation

    normalized = _normalize_invitation_identifier(identifier_type, identifier)
    if not 1 <= lifetime_hours <= 168:
        raise PermissionDenied("Invitation lifetime must be between 1 and 168 hours.")
    if not normalized:
        raise PermissionDenied("A valid invitation identifier is required.")
    if branch is not None:
        if branch.company_id != company.pk:
            raise PermissionDenied("Invitation branch must belong to the target company.")
        allowed = has_permission(actor, "membership.branch.invite", branch=branch) or has_permission(
            actor, "membership.company.invite", company=company
        )
    else:
        allowed = has_permission(actor, "membership.company.invite", company=company)
    if not allowed:
        raise PermissionDenied("Membership invitation is not permitted.")

    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with transaction.atomic():
        invitation = MembershipInvitation.objects.create(
            company=company,
            branch=branch,
            identifier_type=identifier_type,
            identifier_normalized=normalized,
            token_digest=digest,
            invited_by=actor,
            expires_at=timezone.now() + timedelta(hours=lifetime_hours),
        )
        AuditEvent.objects.create(
            actor=actor,
            action="membership.invitation.created",
            target_type="membership_invitation",
            target_id=str(invitation.pk),
            scope_type="branch" if branch else "company",
            scope_id=str(branch.pk if branch else company.pk),
            after={"identifier_type": identifier_type, "identifier_masked": normalized[:2] + "***"},
        )
    return invitation, token


def accept_membership_invitation(*, user, token):
    import hashlib
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, MembershipInvitation

    if not _authenticated_active(user):
        raise PermissionDenied("An active authenticated user is required.")
    digest = hashlib.sha256((token or "").encode("utf-8")).hexdigest()
    with transaction.atomic():
        invitation = MembershipInvitation.objects.select_for_update(of=("self",)).select_related(
            "company", "branch"
        ).filter(token_digest=digest).first()
        if invitation is None or not invitation.is_usable:
            raise PermissionDenied("Invitation is invalid, expired, accepted or revoked.")
        actual = _normalize_invitation_identifier(
            invitation.identifier_type,
            user.email if invitation.identifier_type == "email" else user.mobile,
        )
        if not actual or actual != invitation.identifier_normalized:
            raise PermissionDenied("Invitation identity does not match the authenticated user.")
        membership, created = CompanyMembership.objects.get_or_create(
            user=user,
            company=invitation.company,
            defaults={"status": CompanyMembership.Status.ACTIVE, "joined_at": timezone.now()},
        )
        if not created and membership.status != CompanyMembership.Status.ACTIVE:
            raise PermissionDenied("A suspended or revoked company membership cannot be reactivated by invitation.")
        branch_membership = None
        if invitation.branch_id:
            branch_membership, branch_created = BranchMembership.objects.get_or_create(
                company_membership=membership,
                branch=invitation.branch,
                defaults={"status": BranchMembership.Status.ACTIVE, "joined_at": timezone.now()},
            )
            if not branch_created and branch_membership.status != BranchMembership.Status.ACTIVE:
                raise PermissionDenied("A suspended or revoked branch membership cannot be reactivated by invitation.")
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=("accepted_at",))
        AuditEvent.objects.create(
            actor=user,
            action="membership.invitation.accepted",
            target_type="membership_invitation",
            target_id=str(invitation.pk),
            scope_type="branch" if invitation.branch_id else "company",
            scope_id=str(invitation.branch_id or invitation.company_id),
            after={"company_membership_id": membership.pk, "branch_membership_id": branch_membership.pk if branch_membership else None},
        )
    return membership, branch_membership


def revoke_branch_membership(*, actor, membership):
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, BranchPermissionGrant, RoleAssignment

    branch = membership.branch
    if actor.pk == membership.company_membership.user_id:
        raise PermissionDenied("Self-revocation of branch membership is prohibited.")
    if not has_permission(actor, "membership.branch.revoke", branch=branch):
        raise PermissionDenied("Branch membership revocation is not permitted.")
    with transaction.atomic():
        membership = BranchMembership.objects.select_for_update().get(pk=membership.pk)
        if membership.status == BranchMembership.Status.REVOKED:
            return False
        now = timezone.now()
        membership.status = BranchMembership.Status.REVOKED
        membership.revoked_at = now
        membership.revoked_by = actor
        membership.save(update_fields=("status", "revoked_at", "revoked_by", "updated_at"))
        RoleAssignment.objects.filter(branch_membership=membership, revoked_at__isnull=True).update(
            revoked_at=now, revoked_by=actor
        )
        BranchPermissionGrant.objects.filter(branch_membership=membership, revoked_at__isnull=True).update(
            revoked_at=now, revoked_by=actor
        )
        AuditEvent.objects.create(
            actor=actor,
            action="membership.branch.revoked",
            target_type="branch_membership",
            target_id=str(membership.pk),
            scope_type="branch",
            scope_id=str(branch.pk),
            before={"user_id": membership.company_membership.user_id},
        )
    return True


def revoke_company_membership(*, actor, membership):
    from django.db import transaction
    from django.utils import timezone
    from .access_models import AuditEvent, BranchMembership, BranchPermissionGrant, CompanyPermissionGrant, RoleAssignment

    if actor.pk == membership.user_id:
        raise PermissionDenied("Self-revocation of company membership is prohibited.")
    if not has_permission(actor, "membership.company.revoke", company=membership.company):
        raise PermissionDenied("Company membership revocation is not permitted.")
    with transaction.atomic():
        membership = CompanyMembership.objects.select_for_update().get(pk=membership.pk)
        if membership.status == CompanyMembership.Status.REVOKED:
            return False
        now = timezone.now()
        membership.status = CompanyMembership.Status.REVOKED
        membership.revoked_at = now
        membership.revoked_by = actor
        membership.save(update_fields=("status", "revoked_at", "revoked_by", "updated_at"))
        BranchMembership.objects.filter(
            company_membership=membership, status__in=(BranchMembership.Status.ACTIVE, BranchMembership.Status.SUSPENDED)
        ).update(status=BranchMembership.Status.REVOKED, revoked_at=now, revoked_by=actor)
        RoleAssignment.objects.filter(
            company_membership=membership, revoked_at__isnull=True
        ).update(revoked_at=now, revoked_by=actor)
        CompanyPermissionGrant.objects.filter(
            company_membership=membership, revoked_at__isnull=True
        ).update(revoked_at=now, revoked_by=actor)
        BranchPermissionGrant.objects.filter(
            branch_membership__company_membership=membership, revoked_at__isnull=True
        ).update(revoked_at=now, revoked_by=actor)
        AuditEvent.objects.create(
            actor=actor,
            action="membership.company.revoked",
            target_type="company_membership",
            target_id=str(membership.pk),
            scope_type="company",
            scope_id=str(membership.company_id),
            before={"user_id": membership.user_id},
        )
    return True

