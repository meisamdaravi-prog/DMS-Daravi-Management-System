from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.core.management import call_command

from accounting.models import Branch, Company, Account, DocumentEvent, FinancialDocument, FiscalPeriod, FiscalYear, Item, PostingDefaults, Unit
from identity.access_models import (
    BranchMembership,
    CompanyMembership,
    Permission,
    Role,
    RolePermission,
    RoleAssignment,
)


@override_settings(DMS_ENFORCE_ACCESS_CONTROL=True)
class SensitiveRoutePermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Sensitive Route Company")
        cls.branch = Branch.objects.create(company=cls.company, name="Sensitive Branch", code="SR")
        call_command("seed_rbac", apply=True, verbosity=0)
        User = get_user_model()
        cls.accountant = User.objects.create_user(username="route-accountant", password="Test-Password-123!")
        cls.admin = User.objects.create_user(username="route-company-admin", password="Test-Password-123!")
        cls.accountant_membership = CompanyMembership.objects.create(user=cls.accountant, company=cls.company)
        cls.accountant_branch_membership = BranchMembership.objects.create(
            company_membership=cls.accountant_membership, branch=cls.branch
        )
        cls.admin_membership = CompanyMembership.objects.create(user=cls.admin, company=cls.company)
        RoleAssignment.objects.create(
            company_membership=cls.accountant_membership,
            branch_membership=cls.accountant_branch_membership,
            role=Role.objects.get(company=cls.company, code="accountant"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.admin_membership,
            role=Role.objects.get(company=cls.company, code="company_admin"),
        )
        cls.year = FiscalYear.objects.create(
            name="1405-route", starts_on=date(2026, 3, 21), ends_on=date(2027, 3, 20)
        )
        cls.period = FiscalPeriod.objects.create(
            year=cls.year, name="Farvardin-route",
            starts_on=date(2026, 3, 21), ends_on=date(2026, 4, 20),
        )
        cls.invoice = FinancialDocument.objects.create(
            kind="sale", branch=cls.branch, year=cls.year,
            financial_date=date(2026, 4, 1), total=1000, status="registered",
        )
        cls.foreign_branch = Branch.objects.create(
            company=cls.company, name="Foreign Route Branch", code="S2"
        )
        cls.foreign_invoice = FinancialDocument.objects.create(
            kind="sale", branch=cls.foreign_branch, year=cls.year,
            financial_date=date(2026, 4, 2), total=2000, status="registered",
        )
        unit = Unit.objects.create(name="Route Unit")
        cls.item = Item.objects.create(code="ROUTE-ITEM", name="Route Item", unit=unit)

    def _select_branch(self):
        response = self.client.post("/identity/branches/", {"branch_id": self.branch.pk})
        self.assertEqual(response.status_code, 302)

    def test_branch_accountant_can_read_but_cannot_mutate_company_master_data(self):
        self.client.force_login(self.accountant)
        self._select_branch()
        self.assertEqual(self.client.get("/catalog/item/").status_code, 200)
        self.assertEqual(self.client.get("/catalog/item/new/").status_code, 403)
        self.assertEqual(self.client.post("/catalog/item/new/", {}).status_code, 403)
        self.assertEqual(self.client.post(f"/catalog/item/{self.item.pk}/", {}).status_code, 403)

    def test_company_admin_can_create_and_edit_company_master_data(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/catalog/item/new/").status_code, 200)
        self.assertEqual(self.client.post("/catalog/item/new/", {}).status_code, 200)
        self.assertEqual(self.client.get(f"/catalog/item/{self.item.pk}/").status_code, 200)
        self.assertEqual(self.client.post(f"/catalog/item/{self.item.pk}/", {}).status_code, 200)

    def test_sales_invoice_void_does_not_fall_back_to_generic_operation_void(self):
        accountant_role = Role.objects.get(company=self.company, code="accountant")
        generic_void = Permission.objects.get(code="operation.void")
        RolePermission.objects.create(role=accountant_role, permission=generic_void)
        self.client.force_login(self.accountant)
        self._select_branch()
        response = self.client.post(f"/void/sale/{self.invoice.pk}/")
        self.assertEqual(response.status_code, 403)

    def test_sales_invoice_void_checks_branch_ownership_after_specific_permission(self):
        accountant_role = Role.objects.get(company=self.company, code="accountant")
        sales_void = Permission.objects.get(code="invoice.sales.void")
        RolePermission.objects.create(role=accountant_role, permission=sales_void)
        self.client.force_login(self.accountant)
        self._select_branch()
        own_response = self.client.post(f"/void/sale/{self.invoice.pk}/")
        self.assertEqual(own_response.status_code, 200)
        response = self.client.post(f"/void/sale/{self.foreign_invoice.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_period_close_is_company_admin_only(self):
        self.client.force_login(self.accountant)
        self._select_branch()
        self.assertEqual(self.client.get(f"/close/period/{self.period.pk}/").status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/close/period/{self.period.pk}/").status_code, 200)

    def test_report_center_and_print_reject_foreign_branch_filter(self):
        self.client.force_login(self.accountant)
        self._select_branch()
        query = f"?mode=sale&year={self.year.pk}&branch={self.foreign_branch.pk}"
        report = self.client.get("/report-center/" + query)
        self.assertEqual(report.status_code, 200)
        self.assertFalse(report.context["form"].is_valid())
        self.assertEqual(list(report.context["page"].object_list), [])
        printed = self.client.get("/report-center/print/" + query)
        self.assertEqual(printed.status_code, 400)

    def test_fiscal_year_close_is_company_admin_only(self):
        self.client.force_login(self.accountant)
        self._select_branch()
        self.assertEqual(self.client.get(f"/close/year/{self.year.pk}/").status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/close/year/{self.year.pk}/").status_code, 200)

    def test_company_admin_can_create_posting_defaults_with_company_and_audit(self):
        accounts = [
            Account.objects.create(
                code=f"POST-ROUTE-{index}", name=f"Posting Route {index}",
                level=3, category="asset",
            )
            for index in range(1, 8)
        ]
        payload = {
            field: account.pk
            for field, account in zip(
                ("receivable", "payable", "sales", "purchases", "input_tax", "output_tax", "expense"),
                accounts,
            )
        }
        self.client.force_login(self.admin)
        response = self.client.post("/posting-settings/", payload)
        self.assertEqual(response.status_code, 302)
        defaults = PostingDefaults.objects.get(company=self.company)
        self.assertEqual(defaults.receivable_id, accounts[0].pk)
        event = DocumentEvent.objects.get(
            object_type="posting_defaults", object_id=defaults.pk, action="created"
        )
        self.assertEqual(event.actor_reference, f"user:{self.admin.pk}")
