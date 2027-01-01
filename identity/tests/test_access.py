from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounting.models import Branch, Company, FinancialDocument, FiscalPeriod, FiscalYear
from identity.access import (
    assign_role,
    accept_membership_invitation,
    create_membership_invitation,
    revoke_branch_membership,
    revoke_company_membership,
    company_aggregate_report,
    create_custom_role,
    grant_company_aggregate,
    grant_branch_permission,
    revoke_branch_permission,
    delegate_platform_permission,
    revoke_platform_delegation,
    has_permission,
    resolve_active_context,
    visible_documents,
)
from identity.access_models import (
    BranchMembership,
    CompanyMembership,
    CompanyPermissionGrant,
    Permission,
    PlatformPermissionGrant,
    Role,
    RoleAssignment,
)
from identity.management.commands.seed_rbac import Command as SeedRbacCommand
from django.core.management import call_command


class AccessControlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="DMS Test Company")
        cls.branch_a = Branch.objects.create(company=cls.company, name="Branch A", code="A")
        cls.branch_b = Branch.objects.create(company=cls.company, name="Branch B", code="B")
        call_command("seed_rbac", apply=True, verbosity=0)

        from django.contrib.auth import get_user_model
        User = get_user_model()
        cls.accountant = User.objects.create_user(username="accountant-a", password="test-password-123")
        cls.other_user = User.objects.create_user(username="branch-manager-b", password="test-password-123")
        cls.company_admin = User.objects.create_user(username="company-admin", password="test-password-123")
        cls.platform_admin = User.objects.create_user(username="platform-admin", password="test-password-123")

        cls.accountant_membership = CompanyMembership.objects.create(user=cls.accountant, company=cls.company)
        cls.accountant_branch_a = BranchMembership.objects.create(
            company_membership=cls.accountant_membership, branch=cls.branch_a
        )
        cls.other_membership = CompanyMembership.objects.create(user=cls.other_user, company=cls.company)
        cls.other_branch_b = BranchMembership.objects.create(
            company_membership=cls.other_membership, branch=cls.branch_b
        )
        cls.admin_membership = CompanyMembership.objects.create(user=cls.company_admin, company=cls.company)

        RoleAssignment.objects.create(
            company_membership=cls.accountant_membership,
            branch_membership=cls.accountant_branch_a,
            role=Role.objects.get(company=cls.company, code="accountant"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.other_membership,
            branch_membership=cls.other_branch_b,
            role=Role.objects.get(company=cls.company, code="branch_manager"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.admin_membership,
            role=Role.objects.get(company=cls.company, code="company_admin"),
        )
        PlatformPermissionGrant.objects.create(
            user=cls.platform_admin,
            permission=Permission.objects.get(code="platform.aggregate_report.grant"),
        )

        cls.year = FiscalYear.objects.create(
            name="1405", starts_on=date(2026, 3, 21), ends_on=date(2027, 3, 20)
        )
        cls.period = FiscalPeriod.objects.create(
            year=cls.year, name="Farvardin", starts_on=date(2026, 3, 21), ends_on=date(2026, 4, 20)
        )
        cls.doc_a = FinancialDocument.objects.create(
            kind="sale", branch=cls.branch_a, year=cls.year, financial_date=date(2026, 3, 22), total=Decimal("1000"), status="registered"
        )
        cls.doc_b = FinancialDocument.objects.create(
            kind="sale", branch=cls.branch_b, year=cls.year, financial_date=date(2026, 3, 23), total=Decimal("2500"), status="registered"
        )

    def test_branch_permissions_are_limited_to_the_assigned_branch(self):
        self.assertTrue(has_permission(self.accountant, "invoice.sales.view", branch=self.branch_a))
        self.assertFalse(has_permission(self.accountant, "invoice.sales.view", branch=self.branch_b))
        self.assertFalse(has_permission(self.accountant, "invoice.sales.view"))

    def test_context_and_document_queryset_cannot_be_switched_by_foreign_branch_id(self):
        context = resolve_active_context(self.accountant, branch_id=self.branch_a.pk)
        self.assertEqual(list(visible_documents(context)), [self.doc_a])
        with self.assertRaises(PermissionDenied):
            resolve_active_context(self.accountant, branch_id=self.branch_b.pk)

    def test_company_admin_has_no_implicit_branch_document_access(self):
        self.assertTrue(has_permission(self.company_admin, "report.company_aggregate", company=self.company))
        self.assertFalse(has_permission(self.company_admin, "journal.view", branch=self.branch_a))
        context = resolve_active_context(self.company_admin)
        self.assertEqual(context.scope, "company")
        self.assertEqual(visible_documents(context).count(), 0)

    def test_staff_and_superuser_flags_never_bypass_business_rbac(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        technical_admin = User.objects.create_superuser(
            username="technical-admin", password="test-password-123"
        )
        self.assertFalse(has_permission(technical_admin, "journal.view", branch=self.branch_a))

    def test_aggregate_report_requires_explicit_platform_grant_and_returns_only_aggregates(self):
        with self.assertRaises(PermissionDenied):
            grant_company_aggregate(actor=self.company_admin, company_membership=self.accountant_membership)
        grant = grant_company_aggregate(
            actor=self.platform_admin, company_membership=self.accountant_membership
        )
        self.assertIsNotNone(grant.pk)
        self.assertTrue(has_permission(self.accountant, "report.company_aggregate", company=self.company))
        rows = company_aggregate_report(self.accountant, self.company)
        self.assertEqual(rows, [{"kind": "sale", "document_count": 2, "total_amount": Decimal("3500")}])
        context = resolve_active_context(self.accountant, branch_id=self.branch_a.pk)
        self.assertEqual(list(visible_documents(context)), [self.doc_a])

    def test_branch_manager_can_manage_membership_but_cannot_assign_roles(self):
        self.assertTrue(has_permission(self.other_user, "membership.branch.invite", branch=self.branch_b))
        self.assertTrue(has_permission(self.other_user, "membership.branch.revoke", branch=self.branch_b))
        self.assertFalse(has_permission(self.other_user, "role.assign", company=self.company))

    def test_database_prevents_a_second_company(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Company.objects.create(name="Second Company Is Not Allowed")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Company.objects.create(name="Invalid Singleton Key", singleton_key=2)

    def test_custom_role_cannot_receive_non_assignable_sensitive_permission(self):
        with self.assertRaises(PermissionDenied):
            create_custom_role(
                actor=self.company_admin,
                company=self.company,
                code="custom-sales",
                name="Custom Sales",
                scope=Role.Scope.BRANCH,
                permission_codes=["invoice.sales.edit"],
            )

    def test_company_admin_can_create_custom_role_only_from_assignable_permissions(self):
        admin_branch_membership = BranchMembership.objects.create(
            company_membership=self.admin_membership,
            branch=self.branch_a,
        )
        RoleAssignment.objects.create(
            company_membership=self.admin_membership,
            branch_membership=admin_branch_membership,
            role=Role.objects.get(company=self.company, code="sales_operator"),
        )
        role = create_custom_role(
            actor=self.company_admin,
            company=self.company,
            code="custom-basic-sales",
            name="Basic Sales",
            scope=Role.Scope.BRANCH,
            permission_codes=["invoice.sales.view", "invoice.sales.create"],
        )
        self.assertTrue(role.is_active)
        self.assertEqual(role.role_permissions.count(), 2)

    def test_company_admin_cannot_assign_role_to_self(self):
        role = Role.objects.get(company=self.company, code="accountant")
        with self.assertRaises(PermissionDenied):
            assign_role(
                actor=self.company_admin,
                company_membership=self.admin_membership,
                role=role,
                branch_membership=None,
            )

    def test_revoked_membership_invalidates_branch_permission_immediately(self):
        self.accountant_branch_a.status = BranchMembership.Status.REVOKED
        from django.utils import timezone
        self.accountant_branch_a.revoked_at = timezone.now()
        self.accountant_branch_a.save(update_fields=("status", "revoked_at"))
        self.assertFalse(has_permission(self.accountant, "invoice.sales.view", branch=self.branch_a))


    def test_platform_delegation_requires_root_authority_and_expires(self):
        permission_delegate = Permission.objects.get(code="platform.permission.delegate")
        security_policy = Permission.objects.get(code="platform.security_policy.manage")
        with self.assertRaises(PermissionDenied):
            delegate_platform_permission(
                delegator=self.platform_admin,
                delegate=self.other_user,
                permission_code=security_policy.code,
            )

        PlatformPermissionGrant.objects.create(user=self.platform_admin, permission=permission_delegate)
        PlatformPermissionGrant.objects.create(user=self.platform_admin, permission=security_policy)
        from django.utils import timezone
        delegation = delegate_platform_permission(
            delegator=self.platform_admin,
            delegate=self.other_user,
            permission_code=security_policy.code,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self.assertTrue(has_permission(self.other_user, security_policy.code))
        delegation.expires_at = timezone.now() - timedelta(seconds=1)
        delegation.save(update_fields=("expires_at",))
        self.assertFalse(has_permission(self.other_user, security_policy.code))
        self.assertTrue(revoke_platform_delegation(actor=self.platform_admin, delegation=delegation))
        self.assertFalse(has_permission(self.other_user, security_policy.code))


    def test_branch_manager_invitation_creates_membership_without_role_assignment(self):
        from django.contrib.auth import get_user_model
        invitee = get_user_model().objects.create_user(
            username="invitee-b", password="test-password-123", email="invitee@example.test"
        )
        invitation, token = create_membership_invitation(
            actor=self.other_user,
            company=self.company,
            branch=self.branch_b,
            identifier_type="email",
            identifier="Invitee@Example.Test",
        )
        membership, branch_membership = accept_membership_invitation(user=invitee, token=token)
        self.assertEqual(membership.company_id, self.company.pk)
        self.assertEqual(branch_membership.branch_id, self.branch_b.pk)
        self.assertEqual(RoleAssignment.objects.filter(company_membership=membership).count(), 0)
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.accepted_at)
        with self.assertRaises(PermissionDenied):
            accept_membership_invitation(user=invitee, token=token)

    def test_invitation_identity_mismatch_does_not_create_membership(self):
        from django.contrib.auth import get_user_model
        invitee = get_user_model().objects.create_user(
            username="wrong-invitee", password="test-password-123", email="wrong@example.test"
        )
        _, token = create_membership_invitation(
            actor=self.other_user,
            company=self.company,
            branch=self.branch_b,
            identifier_type="email",
            identifier="right@example.test",
        )
        with self.assertRaises(PermissionDenied):
            accept_membership_invitation(user=invitee, token=token)
        self.assertFalse(CompanyMembership.objects.filter(user=invitee).exists())

    def test_branch_revocation_invalidates_role_assignment_and_access(self):
        from django.contrib.auth import get_user_model
        target = get_user_model().objects.create_user(
            username="revocation-target", password="test-password-123"
        )
        membership = CompanyMembership.objects.create(user=target, company=self.company)
        branch_membership = BranchMembership.objects.create(
            company_membership=membership, branch=self.branch_b
        )
        assign_role(
            actor=self.company_admin,
            company_membership=membership,
            role=Role.objects.get(company=self.company, code="branch_manager"),
            branch_membership=branch_membership,
        )
        self.assertTrue(has_permission(target, "invoice.sales.view", branch=self.branch_b))
        self.assertTrue(revoke_branch_membership(actor=self.other_user, membership=branch_membership))
        self.assertFalse(has_permission(target, "invoice.sales.view", branch=self.branch_b))
        self.assertFalse(RoleAssignment.objects.filter(
            branch_membership=branch_membership, revoked_at__isnull=True
        ).exists())

    def test_company_revocation_cascades_to_branch_roles_and_direct_grants(self):
        grant_company_aggregate(actor=self.platform_admin, company_membership=self.accountant_membership)
        branch_grant = grant_branch_permission(
            actor=self.company_admin,
            branch_membership=self.accountant_branch_a,
            permission_code="invoice.sales.edit",
        )
        self.assertTrue(has_permission(self.accountant, "invoice.sales.edit", branch=self.branch_a))
        self.assertTrue(has_permission(self.accountant, "report.company_aggregate", company=self.company))
        self.assertTrue(revoke_company_membership(actor=self.company_admin, membership=self.accountant_membership))
        self.accountant_membership.refresh_from_db()
        self.accountant_branch_a.refresh_from_db()
        self.assertEqual(self.accountant_membership.status, CompanyMembership.Status.REVOKED)
        self.assertEqual(self.accountant_branch_a.status, BranchMembership.Status.REVOKED)
        self.assertFalse(has_permission(self.accountant, "invoice.sales.view", branch=self.branch_a))
        self.assertFalse(has_permission(self.accountant, "report.company_aggregate", company=self.company))
        branch_grant.refresh_from_db()
        self.assertIsNotNone(branch_grant.revoked_at)
        self.assertFalse(has_permission(self.accountant, "invoice.sales.edit", branch=self.branch_a))


    def test_sales_invoice_edit_is_an_independent_branch_grant(self):
        self.assertFalse(has_permission(self.accountant, "invoice.sales.edit", branch=self.branch_a))
        grant = grant_branch_permission(
            actor=self.company_admin,
            branch_membership=self.accountant_branch_a,
            permission_code="invoice.sales.edit",
        )
        self.assertTrue(has_permission(self.accountant, "invoice.sales.edit", branch=self.branch_a))
        self.assertFalse(has_permission(self.accountant, "invoice.sales.edit", branch=self.branch_b))
        self.assertTrue(revoke_branch_permission(actor=self.company_admin, grant=grant))
        self.assertFalse(has_permission(self.accountant, "invoice.sales.edit", branch=self.branch_a))

    def test_branch_manager_cannot_grant_sensitive_sales_edit_permission(self):
        with self.assertRaises(PermissionDenied):
            grant_branch_permission(
                actor=self.other_user,
                branch_membership=self.accountant_branch_a,
                permission_code="invoice.sales.edit",
            )
