from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin

from accounting.models import Attachment, FinancialDocument, Journal
from .access import has_permission, resolve_active_context, resolve_company_aggregate_context, visible_attachments


PERSONAL_ROUTES = {"save_appearance", "appearance_settings", "choose_language"}
PUBLIC_ROUTES = {"guide"}


class IdentityAccessMiddleware(MiddlewareMixin):
    """Fail-closed HTTP boundary for the accounting application."""

    def process_request(self, request):
        if not getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True):
            return None
        if request.path.startswith(("/static/", "/media/", "/admin/")):
            return None
        user = getattr(request, "user", None)
        if request.path == settings.LOGIN_URL or request.path == "/mfa/login/challenge/":
            return None
        if request.path.startswith("/identity/"):
            if user and user.is_authenticated and not user.is_active:
                return redirect(settings.LOGOUT_REDIRECT_URL)
            if (
                user and user.is_authenticated
                and getattr(user, "force_password_change", False)
                and request.path not in {"/identity/password/change/", "/identity/logout/"}
            ):
                return redirect("/identity/password/change/")
            return None
        if not user or not user.is_authenticated:
            return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
        if not user.is_active:
            return redirect(settings.LOGOUT_REDIRECT_URL)
        if getattr(user, "force_password_change", False):
            return redirect("/identity/password/change/")
        return None

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True):
            return None
        if request.path.startswith(("/identity/", "/static/", "/media/", "/admin/")) or request.path == "/mfa/login/challenge/":
            return None

        route = getattr(getattr(request, "resolver_match", None), "url_name", None)
        if route in PUBLIC_ROUTES:
            return None
        if route in PERSONAL_ROUTES:
            request.active_context = None
            return None

        user = request.user
        method = request.method.upper()
        spec = self._permission_spec(request, route, method)
        if spec is None:
            return HttpResponseForbidden("Access denied.")

        try:
            context = self._resolve_context(request, spec)
        except PermissionDenied:
            if spec[0] in ("branch", "either"):
                request.session.pop("active_branch_id", None)
                return redirect("/identity/branches/")
            return HttpResponseForbidden("Access denied.")

        scope, codes = spec
        if not any(
            has_permission(
                user,
                code,
                company=context.company,
                branch=context.branch if scope in ("branch", "either") else None,
            )
            for code in codes
        ):
            return HttpResponseForbidden("Access denied.")

        request.active_context = context
        if context.scope == "branch" and not self._record_belongs_to_branch(request, route, context):
            raise Http404
        return None

    def _resolve_context(self, request, spec):
        scope = spec[0]
        user = request.user
        if scope == "company":
            return resolve_active_context(user)
        if scope == "company_aggregate":
            return resolve_company_aggregate_context(user)
        if scope == "branch":
            branch_id = request.session.get("active_branch_id")
            if not branch_id:
                raise PermissionDenied("No active branch context.")
            return resolve_active_context(user, branch_id=branch_id, allow_company_scope=False)
        if scope == "either":
            try:
                return resolve_active_context(user)
            except PermissionDenied:
                branch_id = request.session.get("active_branch_id")
                if not branch_id:
                    raise
                return resolve_active_context(user, branch_id=branch_id, allow_company_scope=False)
        raise PermissionDenied("Unknown access scope.")

    def _permission_spec(self, request, route, method):
        branch = lambda code: ("branch", (code,))
        company = lambda code: ("company", (code,))
        either = lambda *codes: ("either", tuple(codes))

        if route in {"catalog_home", "catalog_list"}:
            key = request.resolver_match.kwargs.get("key")
            if key == "branch":
                return company("branch.manage")
            return either("master.view", "master.branch.view")
        if route == "catalog_create":
            key = request.resolver_match.kwargs.get("key")
            if key == "branch":
                return company("branch.manage")
            # Account, Detail, Party, Unit, Item, FiscalYear and FiscalPeriod
            # are company-wide master data, not branch-owned records.
            return company("master.create")
        if route == "catalog_edit":
            key = request.resolver_match.kwargs.get("key")
            if key == "branch":
                return company("branch.manage")
            if method == "POST":
                return company("master.edit")
            return either("master.view", "master.branch.view")
        if route == "catalog_delete":
            return company("master.deactivate")
        if route == "close_period":
            kind = request.resolver_match.kwargs.get("kind")
            code = {"period": "fiscal_period.close", "year": "fiscal_year.close"}.get(kind)
            return company(code) if code else None
        if route == "journal_transition":
            target = request.POST.get("target")
            code = {
                "approved": "journal.approve",
                "final": "journal.finalize",
                "void": "journal.void",
            }.get(target)
            return branch(code) if code else None
        if route == "document_void":
            kind = request.resolver_match.kwargs.get("kind")
            code = {
                "journal": "journal.void",
                "sale": "invoice.sales.void",
                "purchase": "invoice.purchase.void",
            }.get(kind, "operation.void")
            return branch(code)
        if route == "invoice_compose":
            return branch("invoice.sales.create") if method == "POST" and request.POST.get("kind") == "sale" else (
                branch("invoice.purchase.create") if method == "POST" and request.POST.get("kind") == "purchase"
                else branch("invoice.sales.create") if has_permission(request.user, "invoice.sales.create", branch=self._session_branch(request))
                else branch("invoice.purchase.create")
            )
        if route == "invoice_edit":
            doc = FinancialDocument.objects.filter(
                pk=request.resolver_match.kwargs.get("pk")
            ).select_related("branch").first()
            if doc is None:
                raise Http404
            if doc.branch_id != request.session.get("active_branch_id"):
                raise Http404
            action = "view" if method != "POST" else "edit"
            category = "sales" if doc.kind == "sale" else "purchase"
            suffix = "view" if action == "view" else "edit"
            return branch("invoice.{}.{}".format(category, suffix))
        if route == "journal_edit":
            return branch("journal.edit" if method == "POST" else "journal.view")
        if route == "operation_edit":
            return branch("operation.edit" if method == "POST" else "operation.view")
        if route == "settlement_add":
            return branch("settlement.create" if method == "POST" else "settlement.view")
        if route in {"journal_compose", "opening"}:
            return branch("journal.create" if method == "POST" else "journal.view")
        if route == "journal_compose_edit":
            return branch("journal.edit" if method == "POST" else "journal.view")

        mapping = {
            "dashboard": branch("dashboard.view"),
            "journals": branch("journal.view"),
            "journal_detail": branch("journal.view"),
            "trial_balance": branch("report.view"),
            "operations": branch("operation.view"),
            "operation_detail": branch("operation.view"),
            "operation_create": branch("operation.create"),
            "journal_create": branch("journal.create"),
            "financial_report": branch("report.view"),
            "company_aggregate_report": ("company_aggregate", ("report.company_aggregate",)),
            "attachment_download": branch("attachment.view"),
            "attachment_add": branch("attachment.upload"),
            "correction_create": branch("journal.create"),
            "statements": branch("report.view"),
            "journal_print": branch("report.print"),
            "operation_print": branch("report.print"),
            "report_center": branch("report.view"),
            "report_center_print": branch("report.print"),
            "posting_settings": company("settings.manage" if method == "POST" else "settings.view"),
            "chart_install": company("settings.manage"),
            "reconciliation": branch("report.view"),
            "setup_checklist": company("settings.view"),
            "invoice_balances": branch("report.view"),
        }
        return mapping.get(route)

    def _session_branch(self, request):
        branch_id = request.session.get("active_branch_id")
        if not branch_id:
            return None
        try:
            return resolve_active_context(
                request.user, branch_id=branch_id, allow_company_scope=False
            ).branch
        except PermissionDenied:
            return None

    def _record_belongs_to_branch(self, request, route, context):
        kwargs = request.resolver_match.kwargs
        pk = kwargs.get("pk")
        if route in {
            "journal_detail", "journal_transition", "journal_edit", "journal_compose_edit",
            "correction_create", "journal_print",
        }:
            return Journal.objects.filter(pk=pk, branch=context.branch).exists()
        if route in {
            "operation_detail", "operation_edit", "settlement_add", "operation_print", "invoice_edit",
        }:
            return FinancialDocument.objects.filter(pk=pk, branch=context.branch).exists()
        if route == "document_void":
            kind = kwargs.get("kind")
            if kind == "journal":
                return Journal.objects.filter(pk=pk, branch=context.branch).exists()
            return FinancialDocument.objects.filter(pk=pk, branch=context.branch, kind=kind).exists()
        if route == "attachment_download":
            return visible_attachments(context).filter(pk=pk).exists()
        if route == "attachment_add":
            kind = kwargs.get("kind")
            if kind == "journal":
                return Journal.objects.filter(pk=kwargs.get("pk"), branch=context.branch).exists()
            return FinancialDocument.objects.filter(pk=kwargs.get("pk"), branch=context.branch, kind=kind).exists()
        return True
