from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .access import (
    create_custom_role,
    grant_branch_permission,
    has_permission,
    resolve_active_context,
    revoke_branch_permission,
    revoke_company_membership,
)
from .access_models import (
    AuditEvent,
    BranchMembership,
    BranchPermissionGrant,
    CompanyMembership,
    Permission,
    Role,
)
from .role_lifecycle import deactivate_custom_role, update_custom_role


@login_required
def role_management(request):
    try:
        context = resolve_active_context(request.user)
    except PermissionDenied:
        return HttpResponseForbidden("دسترسی شرکتی معتبر وجود ندارد.")
    company = context.company
    can_view = has_permission(request.user, "role.view", company=company)
    can_create = has_permission(request.user, "role.create", company=company)
    can_edit = has_permission(request.user, "role.edit", company=company)
    can_deactivate = has_permission(request.user, "role.deactivate", company=company)
    if not any((can_view, can_create, can_edit, can_deactivate)):
        return HttpResponseForbidden("مجوز مدیریت نقش‌ها لازم است.")

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "create" and can_create:
                role = create_custom_role(
                    actor=request.user, company=company,
                    code=request.POST.get("code", "").strip(),
                    name=request.POST.get("name", "").strip(),
                    scope=request.POST.get("scope", ""),
                    permission_codes=request.POST.getlist("permissions"),
                )
                messages.success(request, f"نقش «{role.name}» ایجاد شد.")
            elif action == "edit" and can_edit:
                role = get_object_or_404(Role, pk=request.POST.get("role_id"), company=company, is_system=False)
                update_custom_role(
                    actor=request.user, role=role,
                    name=request.POST.get("name", ""),
                    permission_codes=request.POST.getlist("permissions"),
                )
                messages.success(request, "نقش سفارشی به‌روزرسانی شد.")
            elif action == "deactivate" and can_deactivate:
                role = get_object_or_404(Role, pk=request.POST.get("role_id"), company=company, is_system=False)
                deactivate_custom_role(actor=request.user, role=role)
                messages.success(request, "نقش غیرفعال شد و انتساب‌های فعال آن لغو شدند.")
            else:
                return HttpResponseForbidden("عملیات مدیریت نقش مجاز نیست.")
        except PermissionDenied:
            return HttpResponseForbidden("عملیات از سقف اختیارات شما فراتر است.")
        except IntegrityError:
            messages.error(request, "کد نقش تکراری یا اطلاعات ناسازگار است.")
        return redirect("identity:role_management")

    roles = Role.objects.filter(company=company).prefetch_related("role_permissions__permission").order_by("scope", "name") if can_view else Role.objects.none()
    permissions = Permission.objects.filter(is_active=True, is_assignable=True, direct_grant_allowed=False).order_by("scope", "code")
    return render(request, "identity/role_management.html", {
        "roles": roles, "permissions": permissions,
        "can_create": can_create, "can_edit": can_edit, "can_deactivate": can_deactivate,
        "can_view": can_view,
    })


@login_required
@require_POST
def company_membership_revoke(request):
    try:
        context = resolve_active_context(request.user)
    except PermissionDenied:
        return HttpResponseForbidden("دسترسی شرکتی معتبر وجود ندارد.")
    if not has_permission(request.user, "membership.company.revoke", company=context.company):
        return HttpResponseForbidden("لغو عضویت شرکتی مجاز نیست.")
    membership = get_object_or_404(
        CompanyMembership, pk=request.POST.get("membership_id"), company=context.company
    )
    try:
        revoke_company_membership(actor=request.user, membership=membership)
    except PermissionDenied:
        return HttpResponseForbidden("لغو این عضویت مجاز نیست.")
    messages.success(request, "عضویت شرکتی لغو شد و دسترسی‌های وابسته باطل شدند.")
    return redirect("identity:company_admin")


@login_required
def sales_invoice_edit_access(request):
    try:
        context = resolve_active_context(request.user)
    except PermissionDenied:
        return HttpResponseForbidden("دسترسی شرکتی معتبر وجود ندارد.")
    company = context.company
    if not has_permission(request.user, "invoice.sales.edit.grant", company=company):
        return HttpResponseForbidden("مجوز مستقل مدیریت اصلاح فاکتور فروش لازم است.")

    memberships = BranchMembership.objects.filter(
        company_membership__company=company,
        company_membership__status=CompanyMembership.Status.ACTIVE,
        status=BranchMembership.Status.ACTIVE,
        branch__active=True,
    ).select_related("branch", "company_membership__user").order_by(
        "branch__name", "company_membership__user__username"
    )
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "grant":
                target = get_object_or_404(memberships, pk=request.POST.get("branch_membership_id"))
                grant_branch_permission(
                    actor=request.user, branch_membership=target,
                    permission_code="invoice.sales.edit",
                )
                messages.success(request, "مجوز اصلاح فاکتور فروش صادر شد.")
            elif action == "revoke":
                grant = get_object_or_404(
                    BranchPermissionGrant.objects.select_related("branch_membership__branch__company"),
                    pk=request.POST.get("grant_id"),
                    branch_membership__branch__company=company,
                    permission__code="invoice.sales.edit",
                    revoked_at__isnull=True,
                )
                revoke_branch_permission(actor=request.user, grant=grant)
                messages.success(request, "مجوز اصلاح فاکتور فروش لغو شد.")
            else:
                return HttpResponseForbidden("عملیات نامعتبر است.")
        except PermissionDenied:
            return HttpResponseForbidden("عملیات مجاز نیست.")
        except IntegrityError:
            messages.error(request, "این مجوز قبلاً صادر شده است.")
        return redirect("identity:sales_invoice_edit_access")

    grants = BranchPermissionGrant.objects.filter(
        branch_membership__in=memberships,
        permission__code="invoice.sales.edit",
        revoked_at__isnull=True,
    ).select_related("branch_membership__branch", "branch_membership__company_membership__user")
    return render(request, "identity/sales_invoice_edit_access.html", {
        "memberships": memberships, "grants": grants,
    })
