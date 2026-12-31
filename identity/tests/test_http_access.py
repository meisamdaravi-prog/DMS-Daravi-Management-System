import tempfile
from pathlib import Path
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from accounting.models import DocumentEvent
from django.utils import timezone

from accounting.models import Account, Attachment, Branch, Company, FinancialDocument, FiscalPeriod, FiscalYear, Journal, PostingDefaults
from accounting.services import register_journal, transition_journal
from identity.access import resolve_active_context, visible_attachments
from identity.access_models import BranchMembership, CompanyMembership, CompanyPermissionGrant, Permission, PlatformPermissionGrant, Role, RoleAssignment
from django.core.management import call_command


@override_settings(DMS_ENFORCE_ACCESS_CONTROL=True)
class IdentityHttpBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="HTTP Boundary Company")
        cls.branch_a = Branch.objects.create(company=cls.company, name="HTTP Branch A", code="HA")
        cls.branch_b = Branch.objects.create(company=cls.company, name="HTTP Branch B", code="HB")
        call_command("seed_rbac", apply=True, verbosity=0)

        User = get_user_model()
        cls.accountant = User.objects.create_user(
            username="http-accountant", password="Test-Password-123!"
        )
        cls.sales_user = User.objects.create_user(
            username="http-sales", password="Test-Password-123!"
        )
        cls.approver_user = User.objects.create_user(
            username="http-approver", password="Test-Password-123!"
        )
        cls.branch_manager_user = User.objects.create_user(
            username="http-branch-manager", password="Test-Password-123!"
        )
        cls.company_admin_user = User.objects.create_user(
            username="http-company-admin", password="Test-Password-123!"
        )
        cls.accountant_company_membership = CompanyMembership.objects.create(
            user=cls.accountant, company=cls.company
        )
        cls.accountant_branch_membership = BranchMembership.objects.create(
            company_membership=cls.accountant_company_membership, branch=cls.branch_a
        )
        cls.sales_company_membership = CompanyMembership.objects.create(
            user=cls.sales_user, company=cls.company
        )
        cls.sales_branch_membership = BranchMembership.objects.create(
            company_membership=cls.sales_company_membership, branch=cls.branch_a
        )
        cls.approver_company_membership = CompanyMembership.objects.create(
            user=cls.approver_user, company=cls.company
        )
        cls.approver_branch_membership = BranchMembership.objects.create(
            company_membership=cls.approver_company_membership, branch=cls.branch_a
        )
        cls.branch_manager_company_membership = CompanyMembership.objects.create(
            user=cls.branch_manager_user, company=cls.company
        )
        cls.branch_manager_branch_membership = BranchMembership.objects.create(
            company_membership=cls.branch_manager_company_membership, branch=cls.branch_a
        )
        cls.company_admin_membership = CompanyMembership.objects.create(
            user=cls.company_admin_user, company=cls.company
        )
        RoleAssignment.objects.create(
            company_membership=cls.accountant_company_membership,
            branch_membership=cls.accountant_branch_membership,
            role=Role.objects.get(company=cls.company, code="accountant"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.sales_company_membership,
            branch_membership=cls.sales_branch_membership,
            role=Role.objects.get(company=cls.company, code="sales_operator"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.approver_company_membership,
            branch_membership=cls.approver_branch_membership,
            role=Role.objects.get(company=cls.company, code="approver"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.branch_manager_company_membership,
            branch_membership=cls.branch_manager_branch_membership,
            role=Role.objects.get(company=cls.company, code="branch_manager"),
        )
        RoleAssignment.objects.create(
            company_membership=cls.company_admin_membership,
            branch_membership=None,
            role=Role.objects.get(company=cls.company, code="company_admin"),
        )
        cls.year = FiscalYear.objects.create(
            name="1405-http", starts_on=date(2026, 3, 21), ends_on=date(2027, 3, 20)
        )
        cls.foreign_invoice = FinancialDocument.objects.create(
            kind="sale", branch=cls.branch_b, year=cls.year,
            financial_date=date(2026, 4, 1), total=1000, status="registered",
        )
        cls.period = FiscalPeriod.objects.create(
            year=cls.year, name="HTTP Farvardin",
            starts_on=date(2026, 3, 21), ends_on=date(2026, 4, 20),
        )
        cls.foreign_journal = Journal.objects.create(
            year=cls.year, period=cls.period, branch=cls.branch_b,
            financial_date=date(2026, 4, 1), description="Foreign branch journal",
        )

    def _select_branch(self, branch_id):
        session = self.client.session
        session["active_branch_id"] = branch_id
        session.save()

    def test_anonymous_user_is_redirected_from_accounting_dashboard(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/identity/login/", response.url)

    def test_unassigned_branch_id_in_session_cannot_switch_active_context(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_b.pk)
        response = self.client.get("/journals/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/identity/branches/", response.url)

    def test_cross_branch_invoice_idor_is_hidden_with_404(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.get(f"/invoices/{self.foreign_invoice.pk}/edit/")
        self.assertEqual(response.status_code, 404)

    def test_role_without_journal_permission_is_denied_over_http(self):
        self.client.force_login(self.sales_user)
        self._select_branch(self.branch_a.pk)
        response = self.client.get("/journals/")
        self.assertEqual(response.status_code, 403)

    def test_operations_list_contains_only_active_branch_documents(self):
        own_invoice = FinancialDocument.objects.create(
            kind="sale", branch=self.branch_a, year=self.year,
            financial_date=date(2026, 4, 2), total=500,
        )
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.get("/operations/")
        self.assertEqual(response.status_code, 200)
        rows = list(response.context["rows"])
        self.assertEqual([row.pk for row in rows], [own_invoice.pk])
        self.assertNotIn(self.foreign_invoice.pk, [row.pk for row in rows])

    def test_company_wide_report_filter_cannot_select_another_branch(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.get(
            f"/reports/?year={self.year.pk}&branch={self.branch_b.pk}&mode=trial"
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].is_valid())
        self.assertEqual(response.context["rows"], [])

    def test_invoice_create_cannot_post_an_unassigned_branch(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.post(
            "/invoices/new/",
            {"kind": "sale", "branch": self.branch_b.pk, "year": self.year.pk},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FinancialDocument.objects.filter(branch=self.branch_b, created_at__gte=self.foreign_invoice.created_at).exclude(pk=self.foreign_invoice.pk).exists())

    def test_invoice_attachments_are_scoped_by_branch_and_kind(self):
        own_invoice = FinancialDocument.objects.create(
            kind="sale", branch=self.branch_a, year=self.year,
            financial_date=date(2026, 4, 3), total=250,
        )
        own_attachment = Attachment.objects.create(
            object_type="sale", object_id=own_invoice.pk, year=self.year,
            file_reference="private/own-invoice.pdf", original_name="own-invoice.pdf",
            media_type="application/pdf", actor_reference="test",
        )
        foreign_attachment = Attachment.objects.create(
            object_type="sale", object_id=self.foreign_invoice.pk, year=self.year,
            file_reference="private/foreign-invoice.pdf", original_name="foreign-invoice.pdf",
            media_type="application/pdf", actor_reference="test",
        )
        context = resolve_active_context(self.accountant, branch_id=self.branch_a.pk)
        visible_ids = set(visible_attachments(context).values_list("pk", flat=True))
        self.assertIn(own_attachment.pk, visible_ids)
        self.assertNotIn(foreign_attachment.pk, visible_ids)

        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.get(f"/attachments/{foreign_attachment.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_cross_branch_operation_print_is_hidden(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.get(f"/print/operation/{self.foreign_invoice.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_cross_branch_attachment_upload_is_hidden(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response = self.client.post(
            f"/attachments/add/sale/{self.foreign_invoice.pk}/",
            {"file": SimpleUploadedFile("proof.pdf", b"%PDF-1.4 test", content_type="application/pdf")},
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Attachment.objects.filter(object_type="sale", object_id=self.foreign_invoice.pk).exists())

    def test_forced_password_change_blocks_identity_management_routes(self):
        self.accountant.force_password_change = True
        self.accountant.save(update_fields=("force_password_change",))
        self.client.force_login(self.accountant)
        response = self.client.get("/identity/company-admin/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/identity/password/change/")

    def test_company_aggregate_report_requires_explicit_company_grant(self):
        response = self.client.get("/company-aggregate/")
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.accountant)
        response = self.client.get("/company-aggregate/")
        self.assertEqual(response.status_code, 403)

    def test_selected_accountant_gets_aggregate_only_report_without_branch_switch(self):
        own_invoice = FinancialDocument.objects.create(
            kind="sale", branch=self.branch_a, year=self.year,
            financial_date=date(2026, 4, 4), total=500, status="registered",
        )
        permission = Permission.objects.get(code="report.company_aggregate")
        CompanyPermissionGrant.objects.create(
            company_membership=self.accountant_company_membership,
            permission=permission,
            granted_by=self.accountant,
        )
        self.client.force_login(self.accountant)
        response = self.client.get("/company-aggregate/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["rows"]), 1)
        row = response.context["rows"][0]
        self.assertEqual(row["kind"], "sale")
        self.assertEqual(row["document_count"], 2)
        self.assertEqual(row["total_amount"], 1500)
        FinancialDocument.objects.create(
            kind="sale", branch=self.branch_a, year=self.year,
            financial_date=date(2026, 4, 5), total=999,
        )
        self.assertEqual(self.client.get("/company-aggregate/").context["rows"][0]["document_count"], 2)
        self.assertEqual(set(row), {"kind", "document_count", "total_amount"})
        self.assertNotIn("documents", response.context)
        self.assertNotIn("document_ids", response.context)

    def test_aggregate_report_access_ends_when_accountant_role_is_revoked(self):
        permission = Permission.objects.get(code="report.company_aggregate")
        CompanyPermissionGrant.objects.create(
            company_membership=self.accountant_company_membership,
            permission=permission,
            granted_by=self.accountant,
        )
        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get("/company-aggregate/").status_code, 200)
        RoleAssignment.objects.filter(
            company_membership=self.accountant_company_membership,
            role__code="accountant",
        ).update(revoked_at=timezone.now())
        self.assertEqual(self.client.get("/company-aggregate/").status_code, 403)

    def test_platform_senior_admin_can_grant_and_revoke_aggregate_report_access(self):
        User=get_user_model()
        platform_user=User.objects.create_user(
            username="http-platform-admin",password="Test-Password-123!"
        )
        platform_permission=Permission.objects.get(code="platform.aggregate_report.grant")
        PlatformPermissionGrant.objects.create(user=platform_user,permission=platform_permission)
        self.client.force_login(platform_user)
        response=self.client.get("/identity/platform/aggregate-access/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response,"http-accountant")

        grant_response=self.client.post("/identity/platform/aggregate-access/",{
            "membership_id":self.accountant_company_membership.pk,"action":"grant"
        })
        self.assertEqual(grant_response.status_code,302)
        self.assertTrue(CompanyPermissionGrant.objects.filter(
            company_membership=self.accountant_company_membership,
            permission__code="report.company_aggregate",revoked_at__isnull=True
        ).exists())

        revoke_response=self.client.post("/identity/platform/aggregate-access/",{
            "membership_id":self.accountant_company_membership.pk,"action":"revoke"
        })
        self.assertEqual(revoke_response.status_code,302)
        self.assertFalse(CompanyPermissionGrant.objects.filter(
            company_membership=self.accountant_company_membership,
            permission__code="report.company_aggregate",revoked_at__isnull=True
        ).exists())

    def test_warehouse_catalog_is_not_exposed_in_phase_one(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        response=self.client.get("/catalog/warehouse/")
        self.assertEqual(response.status_code,404)

    def test_cross_branch_journal_detail_and_print_are_hidden(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        for path in (
            f"/journals/{self.foreign_journal.pk}/",
            f"/print/journal/{self.foreign_journal.pk}/",
            f"/journals/{self.foreign_journal.pk}/edit/",
            f"/journals/{self.foreign_journal.pk}/compose/",
            f"/journals/{self.foreign_journal.pk}/correct/",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code,404)

    def test_journal_approval_requires_a_different_authenticated_actor(self):
        cash = Account.objects.create(
            code="HTTP-CASH", name="HTTP Cash", level=3, category="asset"
        )
        revenue = Account.objects.create(
            code="HTTP-REV", name="HTTP Revenue", level=3, category="revenue"
        )
        journal = register_journal(
            year=self.year,
            period=self.period,
            branch=self.branch_a,
            date=date(2026, 4, 7),
            actor=f"user:{self.sales_user.pk}",
            lines=[
                {"account": cash, "debit": 1000, "credit": 0},
                {"account": revenue, "debit": 0, "credit": 1000},
            ],
        )
        with self.assertRaises(ValueError):
            transition_journal(journal.pk, "approved", f"user:{self.sales_user.pk}")
        journal.refresh_from_db()
        self.assertEqual(journal.status, "registered")

        self.client.force_login(self.approver_user)
        self._select_branch(self.branch_a.pk)
        response = self.client.post(
            f"/journals/{journal.pk}/transition/", {"target": "approved"}
        )
        self.assertEqual(response.status_code, 302)
        journal.refresh_from_db()
        self.assertEqual(journal.status, "approved")
        approval_event = DocumentEvent.objects.get(
            object_type="journal", object_id=journal.pk, action="approved"
        )
        self.assertEqual(approval_event.actor_reference, f"user:{self.approver_user.pk}")

    def test_cross_branch_journal_transition_is_hidden_from_authorized_approver(self):
        self.client.force_login(self.approver_user)
        self._select_branch(self.branch_a.pk)
        response=self.client.post(
            f"/journals/{self.foreign_journal.pk}/transition/",{"target":"approved"}
        )
        self.assertEqual(response.status_code,404)

    def test_posting_settings_get_does_not_create_defaults(self):
        self.client.force_login(self.company_admin_user)
        before = PostingDefaults.objects.count()
        response = self.client.get("/posting-settings/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PostingDefaults.objects.count(), before)

    def test_inactive_account_loses_http_access_immediately(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        type(self.accountant).objects.filter(pk=self.accountant.pk).update(is_active=False)
        response = self.client.get("/journals/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/identity/login/", response.url)

    def test_branch_manager_can_revoke_membership_only_in_active_branch(self):
        self.client.force_login(self.branch_manager_user)
        self._select_branch(self.branch_a.pk)
        response=self.client.get("/identity/branch-invite/")
        self.assertEqual(response.status_code,200)
        self.assertContains(response,"http-accountant")

        revoke=self.client.post("/identity/branch-invite/",{
            "action":"revoke","membership_id":self.accountant_branch_membership.pk
        })
        self.assertEqual(revoke.status_code,302)
        self.accountant_branch_membership.refresh_from_db()
        self.assertEqual(self.accountant_branch_membership.status,BranchMembership.Status.REVOKED)
        self.assertFalse(RoleAssignment.objects.filter(
            branch_membership=self.accountant_branch_membership,revoked_at__isnull=True
        ).exists())

        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        denied = self.client.get("/journals/")
        self.assertEqual(denied.status_code, 302)
        self.assertIn("/identity/branches/", denied.url)

    def test_user_without_membership_permissions_cannot_open_branch_management(self):
        self.client.force_login(self.sales_user)
        self._select_branch(self.branch_a.pk)
        response=self.client.get("/identity/branch-invite/")
        self.assertEqual(response.status_code,403)

    def test_attachment_audit_uses_authenticated_actor_reference(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        own_invoice=FinancialDocument.objects.create(
            kind="sale",branch=self.branch_a,year=self.year,
            financial_date=date(2026,4,6),total=300,status="registered",
        )
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        with tempfile.TemporaryDirectory() as media_root, tempfile.TemporaryDirectory() as private_root:
            with override_settings(MEDIA_ROOT=media_root, PRIVATE_MEDIA_ROOT=private_root):
                response=self.client.post(
                    f"/attachments/add/sale/{own_invoice.pk}/",
                    {"file":SimpleUploadedFile("invoice.pdf",b"%PDF-1.4 audit",content_type="application/pdf")},
                )
                attachment=Attachment.objects.get(object_type="sale",object_id=own_invoice.pk)
                self.assertTrue(Path(private_root, attachment.file_reference).is_file())
                self.assertFalse(Path(media_root, attachment.file_reference).exists())
                download = self.client.get(f"/attachments/{attachment.pk}/")
                self.assertEqual(download.status_code, 200)
                self.assertEqual(b"".join(download.streaming_content), b"%PDF-1.4 audit")
        self.assertEqual(response.status_code,302)
        event=DocumentEvent.objects.get(object_type="sale",object_id=own_invoice.pk,action="attachment_added")
        expected=f"user:{self.accountant.pk}"
        self.assertEqual(attachment.actor_reference,expected)
        self.assertEqual(event.actor_reference,expected)

    def test_cross_branch_operation_detail_edit_and_settlement_are_hidden(self):
        self.client.force_login(self.accountant)
        self._select_branch(self.branch_a.pk)
        for path in (
            f"/operations/{self.foreign_invoice.pk}/",
            f"/operations/{self.foreign_invoice.pk}/edit/",
            f"/operations/{self.foreign_invoice.pk}/allocate/",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code,404)
