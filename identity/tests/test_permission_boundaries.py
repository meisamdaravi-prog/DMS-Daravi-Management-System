from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase, override_settings

from accounting.models import Branch, Company
from identity.access import assign_role, create_custom_role, has_permission
from identity.access_models import (
    BranchMembership,
    CompanyMembership,
    Role,
    RoleAssignment,
    RolePermission,
)


@override_settings(DMS_ENFORCE_ACCESS_CONTROL=True)
class PermissionCeilingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Delegation Ceiling Company")
        cls.branch_a = Branch.objects.create(company=cls.company, name="Ceiling A", code="CA")
        cls.branch_b = Branch.objects.create(company=cls.company, name="Ceiling B", code="CB")
        call_command("seed_rbac", apply=True, verbosity=0)
        User = get_user_model()
        cls.actor = User.objects.create_user(username="ceiling-actor", password="Test-Password-123!")
        cls.target = User.objects.create_user(username="ceiling-target", password="Test-Password-123!")
        cls.actor_company = CompanyMembership.objects.create(user=cls.actor, company=cls.company)
        cls.actor_branch = BranchMembership.objects.create(
            company_membership=cls.actor_company, branch=cls.branch_a
        )
        cls.target_company = CompanyMembership.objects.create(user=cls.target, company=cls.company)
        cls.target_branch_a = BranchMembership.objects.create(
            company_membership=cls.target_company, branch=cls.branch_a
        )
        cls.target_branch_b = BranchMembership.objects.create(
            company_membership=cls.target_company, branch=cls.branch_b
        )
        RoleAssignment.objects.create(
            company_membership=cls.actor_company,
            role=Role.objects.get(company=cls.company, code="company_admin"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.actor_company,
            branch_membership=cls.actor_branch,
            role=Role.objects.get(company=cls.company, code="sales_operator"),
        )

    def test_custom_role_creation_cannot_exceed_creator_effective_permissions(self):
        with self.assertRaises(PermissionDenied):
            create_custom_role(
                actor=self.actor,
                company=self.company,
                code="custom-out-of-ceiling",
                name="Out of Ceiling",
                scope=Role.Scope.BRANCH,
                permission_codes=["journal.create"],
            )

    def test_custom_role_can_only_be_assigned_in_a_branch_within_assignors_ceiling(self):
        role = create_custom_role(
            actor=self.actor,
            company=self.company,
            code="custom-sales-ceiling",
            name="Sales Ceiling",
            scope=Role.Scope.BRANCH,
            permission_codes=["invoice.sales.view"],
        )
        assignment = assign_role(
            actor=self.actor,
            company_membership=self.target_company,
            branch_membership=self.target_branch_a,
            role=role,
        )
        self.assertIsNotNone(assignment.pk)
        self.assertTrue(has_permission(self.target, "invoice.sales.view", branch=self.branch_a))
        with self.assertRaises(PermissionDenied):
            assign_role(
                actor=self.actor,
                company_membership=self.target_company,
                branch_membership=self.target_branch_b,
                role=role,
            )


@override_settings(DMS_ENFORCE_ACCESS_CONTROL=True)
class MembershipVisibilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Membership Visibility Company")
        cls.branch = Branch.objects.create(company=cls.company, name="Visibility Branch", code="MV")
        call_command("seed_rbac", apply=True, verbosity=0)
        User = get_user_model()
        cls.inviter = User.objects.create_user(username="invite-only-user", password="Test-Password-123!")
        cls.branch_target = User.objects.create_user(username="hidden-branch-member", password="Test-Password-123!")
        cls.company_operator = User.objects.create_user(username="branch-admin-only-user", password="Test-Password-123!")

        inviter_company = CompanyMembership.objects.create(user=cls.inviter, company=cls.company)
        inviter_branch = BranchMembership.objects.create(company_membership=inviter_company, branch=cls.branch)
        target_company = CompanyMembership.objects.create(user=cls.branch_target, company=cls.company)
        BranchMembership.objects.create(company_membership=target_company, branch=cls.branch)

        invite_role = Role.objects.create(
            company=cls.company, code="branch-invite-only", name="Branch Invite Only",
            scope=Role.Scope.BRANCH, is_system=False,
        )
        RolePermission.objects.bulk_create([
            RolePermission(role=invite_role, permission=__import__("identity.access_models", fromlist=["Permission"]).Permission.objects.get(code="membership.branch.invite"))
        ])
        RoleAssignment.objects.create(
            company_membership=inviter_company, branch_membership=inviter_branch, role=invite_role
        )

        operator_membership = CompanyMembership.objects.create(user=cls.company_operator, company=cls.company)
        manage_role = Role.objects.create(
            company=cls.company, code="branch-manage-only", name="Branch Manage Only",
            scope=Role.Scope.COMPANY, is_system=False,
        )
        from identity.access_models import Permission
        RolePermission.objects.bulk_create([
            RolePermission(role=manage_role, permission=Permission.objects.get(code="branch.manage"))
        ])
        RoleAssignment.objects.create(company_membership=operator_membership, role=manage_role)

    def test_branch_inviter_without_view_permission_cannot_enumerate_members(self):
        self.client.force_login(self.inviter)
        session = self.client.session
        session["active_branch_id"] = self.branch.pk
        session.save()
        response = self.client.get("/identity/branch-invite/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "دعوت به شعبه")
        self.assertNotContains(response, "hidden-branch-member")
        self.assertEqual(response.context["memberships"].count(), 0)

    def test_branch_manager_permission_alone_cannot_enumerate_company_memberships(self):
        self.client.force_login(self.company_operator)
        response = self.client.get("/identity/company-admin/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "hidden-branch-member")
        self.assertFalse(response.context["can_view_memberships"])
        self.assertEqual(response.context["memberships"].count(), 0)
