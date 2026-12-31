from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class CompanySingleton(models.Model):
    """Database-enforced pointer to the one company supported by Phase 1."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    company = models.OneToOneField("accounting.Company", on_delete=models.PROTECT, related_name="singleton")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name="identity_company_singleton_id_one"),
        ]


class CompanyMembership(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        REVOKED = "revoked", "Revoked"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="company_memberships")
    company = models.ForeignKey("accounting.Company", on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    joined_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_company_memberships")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "company"), name="identity_company_membership_unique"),
            models.CheckConstraint(
                condition=(Q(status="revoked", revoked_at__isnull=False) | ~Q(status="revoked")),
                name="identity_company_membership_revoked_timestamp",
            ),
        ]

    def __str__(self):
        return f"{self.user} @ {self.company}"


class BranchMembership(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        REVOKED = "revoked", "Revoked"

    company_membership = models.ForeignKey(CompanyMembership, on_delete=models.PROTECT, related_name="branch_memberships")
    branch = models.ForeignKey("accounting.Branch", on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    joined_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_branch_memberships")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("company_membership", "branch"), name="identity_branch_membership_unique"),
            models.CheckConstraint(
                condition=(Q(status="revoked", revoked_at__isnull=False) | ~Q(status="revoked")),
                name="identity_branch_membership_revoked_timestamp",
            ),
        ]

    def clean(self):
        super().clean()
        if self.company_membership_id and self.branch_id:
            company_id = CompanyMembership.objects.filter(pk=self.company_membership_id).values_list("company_id", flat=True).first()
            branch_company_id = self.branch.company_id
            if company_id != branch_company_id:
                raise ValidationError("Branch must belong to the company membership's company.")

    def __str__(self):
        return f"{self.company_membership.user} @ {self.branch}"


class MembershipInvitation(models.Model):
    class IdentifierType(models.TextChoices):
        EMAIL = "email", "Email"
        MOBILE = "mobile", "Mobile"

    company = models.ForeignKey("accounting.Company", on_delete=models.PROTECT, related_name="membership_invitations")
    branch = models.ForeignKey("accounting.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="membership_invitations")
    identifier_type = models.CharField(max_length=8, choices=IdentifierType.choices)
    identifier_normalized = models.CharField(max_length=254)
    token_digest = models.CharField(max_length=64, unique=True)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_membership_invitations")
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [models.Index(fields=("company", "branch", "expires_at"), name="identity_invite_scope_exp_idx")]

    def clean(self):
        super().clean()
        if self.branch_id and self.company_id and self.branch.company_id != self.company_id:
            raise ValidationError("Invitation branch must belong to its target company.")

    @property
    def is_usable(self):
        return not self.accepted_at and not self.revoked_at and self.expires_at > timezone.now()


class Permission(models.Model):
    class Scope(models.TextChoices):
        PLATFORM = "platform", "Platform"
        COMPANY = "company", "Company"
        BRANCH = "branch", "Branch"
        PERSONAL = "personal", "Personal"

    code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    scope = models.CharField(max_length=12, choices=Scope.choices)
    description = models.TextField(blank=True)
    is_assignable = models.BooleanField(default=False)
    direct_grant_allowed = models.BooleanField(default=False)
    is_delegable = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("code",)
        constraints = [
            models.CheckConstraint(
                condition=Q(direct_grant_allowed=False) | Q(is_assignable=False),
                name="identity_direct_grant_not_assignable",
            ),
            models.CheckConstraint(
                condition=Q(is_delegable=False) | Q(scope="platform"),
                name="identity_only_platform_permission_delegable",
            ),
        ]

    def clean(self):
        super().clean()
        if self.direct_grant_allowed and self.scope not in (self.Scope.COMPANY, self.Scope.BRANCH):
            raise ValidationError("Direct grants are supported only for company- or branch-scoped permissions.")
        if self.is_delegable and self.scope != self.Scope.PLATFORM:
            raise ValidationError("Only platform permissions can be delegated.")


class Role(models.Model):
    class Scope(models.TextChoices):
        COMPANY = "company", "Company"
        BRANCH = "branch", "Branch"

    company = models.ForeignKey("accounting.Company", on_delete=models.PROTECT, related_name="access_roles")
    code = models.SlugField(max_length=60)
    name = models.CharField(max_length=120)
    scope = models.CharField(max_length=10, choices=Scope.choices)
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="created_access_roles")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("company", "code"), name="identity_role_company_code_unique")]

    def __str__(self):
        return f"{self.company}: {self.code}"


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="role_permissions")
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT, related_name="role_permissions")

    class Meta:
        constraints = [models.UniqueConstraint(fields=("role", "permission"), name="identity_role_permission_unique")]

    def clean(self):
        super().clean()
        if self.role_id and self.permission_id:
            role = self.role
            permission = self.permission
            if not permission.is_active or permission.direct_grant_allowed or permission.scope != role.scope:
                raise ValidationError("Permission is inactive, direct-grant-only, or has an incompatible scope.")
            if not role.is_system and not permission.is_assignable:
                raise ValidationError("Custom roles may contain only assignable permissions.")
            if permission.direct_grant_allowed and not (
                role.is_system and role.code == "company_admin"
                and role.scope == Role.Scope.COMPANY and permission.scope == Permission.Scope.COMPANY
            ):
                raise ValidationError("This permission is reserved for the company_admin system role and direct grants.")


class RoleAssignment(models.Model):
    company_membership = models.ForeignKey(CompanyMembership, on_delete=models.PROTECT, related_name="role_assignments")
    branch_membership = models.ForeignKey(BranchMembership, null=True, blank=True, on_delete=models.PROTECT, related_name="role_assignments")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="created_role_assignments")
    assigned_at = models.DateTimeField(default=timezone.now)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_role_assignments")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("company_membership", "role"),
                condition=Q(branch_membership__isnull=True, revoked_at__isnull=True),
                name="identity_active_company_role_unique",
            ),
            models.UniqueConstraint(
                fields=("company_membership", "branch_membership", "role"),
                condition=Q(branch_membership__isnull=False, revoked_at__isnull=True),
                name="identity_active_branch_role_unique",
            ),
        ]

    def clean(self):
        super().clean()
        if not (self.company_membership_id and self.role_id):
            return
        if self.role.company_id != self.company_membership.company_id:
            raise ValidationError("Role and membership must belong to the same company.")
        if self.role.scope == Role.Scope.COMPANY and self.branch_membership_id:
            raise ValidationError("Company roles cannot have a branch membership.")
        if self.role.scope == Role.Scope.BRANCH:
            if not self.branch_membership_id:
                raise ValidationError("Branch roles require a branch membership.")
            if self.branch_membership.company_membership_id != self.company_membership_id:
                raise ValidationError("Branch membership must belong to the same user and company membership.")
            if self.branch_membership.branch.company_id != self.role.company_id:
                raise ValidationError("Branch role must belong to the role's company.")


class PlatformPermissionGrant(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="platform_permission_grants")
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT, related_name="platform_grants")
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="issued_platform_grants")
    grantor_reference = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_platform_grants")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "permission"), condition=Q(revoked_at__isnull=True), name="identity_active_platform_grant_unique"),
        ]

    def clean(self):
        super().clean()
        if self.permission_id and self.permission.scope != Permission.Scope.PLATFORM:
            raise ValidationError("Platform grants require a platform-scoped permission.")


class PlatformDelegation(models.Model):
    delegator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="platform_delegations_made")
    delegate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="platform_delegations_received")
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT, related_name="platform_delegations")
    grant = models.OneToOneField(PlatformPermissionGrant, on_delete=models.PROTECT, related_name="delegation")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_platform_delegations")
    revoked_at = models.DateTimeField(null=True, blank=True)

    def clean(self):
        super().clean()
        if self.permission_id and (self.permission.scope != Permission.Scope.PLATFORM or not self.permission.is_delegable):
            raise ValidationError("Only explicitly delegable platform permissions can be delegated.")
        if self.delegator_id and self.delegate_id and self.delegator_id == self.delegate_id:
            raise ValidationError("Platform permissions cannot be delegated to oneself.")
        if self.grant_id and self.delegate_id and self.grant.user_id != self.delegate_id:
            raise ValidationError("Delegation and grant must target the same user.")


class CompanyPermissionGrant(models.Model):
    company_membership = models.ForeignKey(CompanyMembership, on_delete=models.PROTECT, related_name="direct_permission_grants")
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT, related_name="company_direct_grants")
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_company_permission_grants")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_company_permission_grants")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("company_membership", "permission"), condition=Q(revoked_at__isnull=True), name="identity_active_company_direct_grant_unique"),
        ]

    def clean(self):
        super().clean()
        if self.permission_id and not (
            self.permission.scope == Permission.Scope.COMPANY and self.permission.direct_grant_allowed
        ):
            raise ValidationError("Only direct-grant-only company permissions can use CompanyPermissionGrant.")



class BranchPermissionGrant(models.Model):
    branch_membership = models.ForeignKey(BranchMembership, on_delete=models.PROTECT, related_name="direct_permission_grants")
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT, related_name="branch_direct_grants")
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_branch_permission_grants")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="revoked_branch_permission_grants")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("branch_membership", "permission"),
                condition=Q(revoked_at__isnull=True),
                name="identity_active_branch_direct_grant_unique",
            ),
        ]

    def clean(self):
        super().clean()
        if self.permission_id and not (
            self.permission.scope == Permission.Scope.BRANCH and self.permission.direct_grant_allowed
        ):
            raise ValidationError("Only direct-grant-allowed branch permissions can use BranchPermissionGrant.")


class BootstrapRecord(models.Model):
    company = models.OneToOneField("accounting.Company", on_delete=models.PROTECT, related_name="identity_bootstrap")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="company_bootstrap")
    initiated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="company_bootstraps_initiated")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    catalog_version = models.CharField(max_length=40)
    execution_id = models.UUIDField(default=uuid4, unique=True, editable=False)


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="identity_audit_events")
    actor_type = models.CharField(max_length=40, default="user")
    actor_reference = models.CharField(max_length=120, blank=True)
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=80)
    target_id = models.CharField(max_length=80)
    scope_type = models.CharField(max_length=20, blank=True)
    scope_id = models.CharField(max_length=80, blank=True)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    correlation_id = models.UUIDField(default=uuid4, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [models.Index(fields=("target_type", "target_id", "created_at"), name="identity_audit_target_idx")]
        ordering = ("-created_at",)
