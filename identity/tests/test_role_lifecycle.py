from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase, override_settings

from accounting.models import Branch, Company
from identity.access import create_custom_role
from identity.access_models import BranchMembership, CompanyMembership, Role, RoleAssignment
from identity.role_lifecycle import deactivate_custom_role, update_custom_role


@override_settings(DMS_ENFORCE_ACCESS_CONTROL=True)
class CustomRoleLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Role Lifecycle Company")
        cls.branch = Branch.objects.create(company=cls.company, name="Lifecycle Branch", code="RLC")
        call_command("seed_rbac", apply=True, verbosity=0)
        User = get_user_model()
        cls.actor = User.objects.create_user(username="role-lifecycle-admin", password="Test-Password-123!")
        cls.target = User.objects.create_user(username="role-lifecycle-target", password="Test-Password-123!")
        cls.actor_company = CompanyMembership.objects.create(user=cls.actor, company=cls.company)
        cls.actor_branch = BranchMembership.objects.create(company_membership=cls.actor_company, branch=cls.branch)
        cls.target_company = CompanyMembership.objects.create(user=cls.target, company=cls.company)
        cls.target_branch = BranchMembership.objects.create(company_membership=cls.target_company, branch=cls.branch)
        RoleAssignment.objects.create(
            company_membership=cls.actor_company,
            role=Role.objects.get(company=cls.company, code="company_admin"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.actor_company,
            branch_membership=cls.actor_branch,
            role=Role.objects.get(company=cls.company, code="sales_operator"),
        )

    def test_custom_role_can_be_updated_within_actor_permission_ceiling(self):
        role = create_custom_role(
            actor=self.actor, company=self.company, code="lifecycle-sales",
            name="Sales Limited", scope=Role.Scope.BRANCH,
            permission_codes=["invoice.sales.view"],
        )
        updated = update_custom_role(
            actor=self.actor, role=role, name="Sales Read Only",
            permission_codes=["invoice.sales.view"],
        )
        self.assertEqual(updated.name, "Sales Read Only")
        self.assertEqual(
            list(updated.role_permissions.values_list("permission__code", flat=True)),
            ["invoice.sales.view"],
        )

    def test_custom_role_update_rejects_permissions_outside_actor_ceiling(self):
        role = create_custom_role(
            actor=self.actor, company=self.company, code="lifecycle-sales-2",
            name="Sales Limited", scope=Role.Scope.BRANCH,
            permission_codes=["invoice.sales.view"],
        )
        with self.assertRaises(PermissionDenied):
            update_custom_role(
                actor=self.actor, role=role, name="Escalated",
                permission_codes=["journal.create"],
            )
        role.refresh_from_db()
        self.assertEqual(role.name, "Sales Limited")

    def test_deactivation_revokes_assignments_and_preserves_role_history(self):
        role = create_custom_role(
            actor=self.actor, company=self.company, code="lifecycle-deactivate",
            name="Temporary Sales", scope=Role.Scope.BRANCH,
            permission_codes=["invoice.sales.view"],
        )
        assignment = RoleAssignment.objects.create(
            company_membership=self.target_company,
            branch_membership=self.target_branch,
            role=role,
            assigned_by=self.actor,
        )
        self.assertTrue(deactivate_custom_role(actor=self.actor, role=role))
        role.refresh_from_db()
        assignment.refresh_from_db()
        self.assertFalse(role.is_active)
        self.assertIsNotNone(assignment.revoked_at)
        self.assertEqual(role.role_permissions.count(), 1)

    def test_system_role_cannot_be_deactivated(self):
        role = Role.objects.get(company=self.company, code="company_admin")
        with self.assertRaises(PermissionDenied):
            deactivate_custom_role(actor=self.actor, role=role)
