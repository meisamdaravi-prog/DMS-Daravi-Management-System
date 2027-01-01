from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounting.models import Branch
from .access import (
    accept_membership_invitation as accept_invitation_service,
    assign_role,
    create_membership_invitation,
    grant_company_aggregate,
    revoke_company_aggregate,
    revoke_branch_membership,
    has_permission,
    resolve_active_context,
)
from mfa.models import MFAChannelConfiguration, MFAPlatformPolicy, UserDeliveryAddress, UserMFASettings
from mfa.services import issue_otp
from mfa.ip_throttle import enforce_ip_limit, request_client_ip
from .access_models import (
    AuditEvent,
    BranchMembership,
    CompanyMembership,
    Role,
    CompanyPermissionGrant,
)


def login_view(request):
    if request.user.is_authenticated:
        if getattr(request.user, "force_password_change", False):
            return redirect("identity:password_change")
        return redirect("identity:select_branch")
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST":
        try:
            enforce_ip_limit(
                client_ip=request_client_ip(request), action="login_attempt", limit=30
            )
        except PermissionDenied:
            form.add_error(None, "تعداد تلاش‌های ورود از این مبدأ بیش از حد مجاز است؛ ۱۵ دقیقه بعد تلاش کنید.")
            return render(request, "identity/login.html", {"form": form, "next": request.GET.get("next", "")})
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        platform_policy = MFAPlatformPolicy.objects.filter(pk=1).first()
        user_policy = UserMFASettings.objects.filter(user=user, is_enabled=True).first()
        require_mfa = bool((platform_policy and platform_policy.require_mfa) or user_policy)
        if require_mfa:
            channel = user_policy.preferred_channel if user_policy else ""
            destinations = UserDeliveryAddress.objects.filter(
                user=user, is_active=True, is_verified=True,
                channel__in=("email", "bale"),
            )
            if channel:
                destinations = destinations.filter(channel=channel)
            destination = destinations.filter(
                channel__in=MFAChannelConfiguration.objects.filter(is_enabled=True).values("channel")
            ).first()
            if destination is None:
                form.add_error(None, "برای این حساب مقصد تأییدشده OTP در دسترس نیست؛ با مدیر سامانه تماس بگیرید.")
            else:
                try:
                    request.session.cycle_key()
                    challenge = issue_otp(
                        user=user, channel=destination.channel, purpose="login_mfa",
                        binding=request.session.session_key, client_ip=request_client_ip(request),
                    )
                    request.session["mfa_pending_user_id"] = user.pk
                    request.session["mfa_login_challenge_id"] = str(challenge.pk)
                    request.session["mfa_login_channel"] = destination.channel
                    next_url = request.POST.get("next") or request.GET.get("next")
                    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                        request.session["mfa_login_next"] = next_url
                    request.session.set_expiry(600)
                    return redirect("mfa:login_challenge")
                except Exception:
                    form.add_error(None, "ارسال کد تأیید انجام نشد؛ امکان ورود وجود ندارد. لطفاً بعداً تلاش کنید.")
        else:
            login(request, user)
            request.session.pop("active_branch_id", None)
            if getattr(user, "force_password_change", False):
                return redirect("identity:password_change")
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                return redirect(next_url)
            return redirect("identity:select_branch")
    return render(request, "identity/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_POST
@login_required
def logout_view(request):
    logout(request)
    return redirect("identity:login")


@login_required
def force_password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        user.force_password_change = False
        user.save(update_fields=("force_password_change",))
        update_session_auth_hash(request, user)
        messages.success(request, "گذرواژه با موفقیت تغییر کرد.")
        return redirect("identity:select_branch")
    return render(request, "identity/password_change.html", {"form": form})


@login_required
def select_branch(request):
    memberships = BranchMembership.objects.select_related(
        "branch", "company_membership__company"
    ).filter(
        company_membership__user=request.user,
        company_membership__status=CompanyMembership.Status.ACTIVE,
        status=BranchMembership.Status.ACTIVE,
        branch__active=True,
    ).order_by("branch__name")

    if request.method == "POST":
        branch_id = request.POST.get("branch_id")
        try:
            context = resolve_active_context(
                request.user, branch_id=branch_id, allow_company_scope=False
            )
        except (PermissionDenied, ValueError, TypeError):
            return render(request, "identity/select_branch.html", {
                "memberships": memberships, "error": "شعبه انتخاب‌شده معتبر یا مجاز نیست."
            }, status=403)
        request.session["active_branch_id"] = context.branch.pk
        return redirect("/")

    if not memberships.exists():
        try:
            context = resolve_active_context(request.user)
        except PermissionDenied:
            return render(request, "identity/no_access.html", status=403)
        if has_permission(request.user, "role.assign", company=context.company):
            return redirect("identity:company_admin")
        return render(request, "identity/no_access.html", status=403)

    return render(request, "identity/select_branch.html", {"memberships": memberships})


@login_required
def company_admin(request):
    try:
        context = resolve_active_context(request.user)
    except PermissionDenied:
        return HttpResponseForbidden("دسترسی شرکتی معتبر وجود ندارد.")
    company = context.company
    can_view_memberships = has_permission(request.user, "membership.company.view", company=company)
    can_invite = has_permission(request.user, "membership.company.invite", company=company)
    can_manage_branches = has_permission(request.user, "branch.manage", company=company)
    can_assign_roles = (
        has_permission(request.user, "role.assign", company=company)
        and has_permission(request.user, "role.view", company=company)
    )
    if not (can_view_memberships or can_invite or can_manage_branches or can_assign_roles):
        return HttpResponseForbidden("دسترسی مدیر شرکت لازم است.")

    branches = Branch.objects.filter(company=company).order_by("name")
    memberships = CompanyMembership.objects.filter(company=company).select_related("user").prefetch_related(
        "branch_memberships__branch", "role_assignments__role", "user__mfa_delivery_addresses"
    ).order_by("user__username") if can_view_memberships else CompanyMembership.objects.none()
    roles = Role.objects.filter(company=company, is_active=True).order_by("scope", "name") if can_assign_roles else Role.objects.none()

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "invite":
                branch = None
                branch_id = request.POST.get("branch_id")
                if branch_id:
                    branch = get_object_or_404(Branch, pk=branch_id, company=company, active=True)
                invitation, token = create_membership_invitation(
                    actor=request.user,
                    company=company,
                    identifier_type=request.POST.get("identifier_type", "email"),
                    identifier=request.POST.get("identifier", ""),
                    branch=branch,
                )
                return render(request, "identity/company_admin.html", {
                    "branches": branches, "memberships": memberships, "roles": roles,
                    "can_view_memberships": can_view_memberships, "can_invite": can_invite,
                    "can_assign_roles": can_assign_roles, "can_manage_branches": can_manage_branches,
                    "invitation_token": token, "invitation": invitation,
                    "success": "دعوت ایجاد شد؛ این توکن فقط یک‌بار نمایش داده می‌شود.",
                })
            if action == "assign":
                if not (can_view_memberships and can_assign_roles):
                    raise PermissionDenied
                membership = get_object_or_404(CompanyMembership, pk=request.POST.get("membership_id"), company=company)
                branch_membership = get_object_or_404(
                    BranchMembership,
                    pk=request.POST.get("branch_membership_id"),
                    company_membership=membership,
                    status=BranchMembership.Status.ACTIVE,
                )
                role = get_object_or_404(
                    Role, company=company, code=request.POST.get("role_code"),
                    scope=Role.Scope.BRANCH, is_active=True,
                )
                assign_role(
                    actor=request.user,
                    company_membership=membership,
                    branch_membership=branch_membership,
                    role=role,
                )
                messages.success(request, "نقش شعبه‌ای با موفقیت انتساب یافت.")
                return redirect("identity:company_admin")
            if action == "create_branch":
                if not has_permission(request.user, "branch.manage", company=company):
                    raise PermissionDenied
                branch = Branch.objects.create(
                    company=company,
                    code=request.POST.get("code", "").strip(),
                    name=request.POST.get("name", "").strip(),
                    active=True,
                )
                AuditEvent.objects.create(
                    actor=request.user,
                    action="branch.created",
                    target_type="branch",
                    target_id=str(branch.pk),
                    scope_type="company",
                    scope_id=str(company.pk),
                    after={"code": branch.code, "name": branch.name},
                )
                messages.success(request, "شعبه ایجاد شد.")
                return redirect("identity:company_admin")
        except PermissionDenied:
            return HttpResponseForbidden("عملیات مجاز نیست.")
        except IntegrityError:
            return render(request, "identity/company_admin.html", {
                "branches": branches, "memberships": memberships, "roles": roles,
                "can_view_memberships": can_view_memberships, "can_invite": can_invite,
                "can_assign_roles": can_assign_roles, "can_manage_branches": can_manage_branches,
                "error": "اطلاعات تکراری یا ناسازگار است؛ هیچ تغییری ثبت نشد.",
            }, status=400)

    return render(request, "identity/company_admin.html", {
        "branches": branches, "memberships": memberships, "roles": roles,
        "can_view_memberships": can_view_memberships, "can_invite": can_invite,
        "can_assign_roles": can_assign_roles, "can_manage_branches": can_manage_branches,
    })


@login_required
def branch_invite(request):
    try:
        context = resolve_active_context(
            request.user,
            branch_id=request.session.get("active_branch_id"),
            allow_company_scope=False,
        )
    except PermissionDenied:
        return HttpResponseForbidden("ابتدا شعبه مجاز را انتخاب کنید.")

    can_view = has_permission(request.user, "membership.branch.view", branch=context.branch)
    can_invite = has_permission(request.user, "membership.branch.invite", branch=context.branch)
    can_revoke = has_permission(request.user, "membership.branch.revoke", branch=context.branch) and can_view
    if not (can_view or can_invite):
        return HttpResponseForbidden("مدیریت عضویت این شعبه مجاز نیست.")

    memberships = BranchMembership.objects.filter(
        branch=context.branch,
        status=BranchMembership.Status.ACTIVE,
        company_membership__status=CompanyMembership.Status.ACTIVE,
    ).select_related("company_membership__user").order_by("company_membership__user__username") if can_view else BranchMembership.objects.none()

    if request.method == "POST":
        action = request.POST.get("action", "invite")
        try:
            if action == "revoke" and can_revoke:
                membership = get_object_or_404(memberships, pk=request.POST.get("membership_id"))
                revoke_branch_membership(actor=request.user, membership=membership)
                messages.success(request, "عضویت کاربر در این شعبه لغو شد.")
                return redirect("identity:branch_invite")
            if action == "invite" and can_invite:
                invitation, token = create_membership_invitation(
                    actor=request.user,
                    company=context.company,
                    branch=context.branch,
                    identifier_type=request.POST.get("identifier_type", "email"),
                    identifier=request.POST.get("identifier", ""),
                )
                return render(request, "identity/branch_invite.html", {
                    "token": token, "invitation": invitation, "branch": context.branch,
                    "memberships": memberships, "can_view": can_view, "can_invite": can_invite,
                    "can_revoke": can_revoke, "current_user_id": request.user.pk,
                })
            return HttpResponseForbidden("عملیات عضویت مجاز نیست.")
        except PermissionDenied:
            return HttpResponseForbidden("عملیات عضویت مجاز نیست.")

    return render(request, "identity/branch_invite.html", {
        "branch": context.branch,
        "memberships": memberships,
        "can_view": can_view,
        "can_invite": can_invite,
        "can_revoke": can_revoke,
        "current_user_id": request.user.pk,
    })


@login_required
def accept_invitation(request):
    if request.method == "POST":
        token = request.POST.get("token", "")
        try:
            accept_invitation_service(user=request.user, token=token)
        except PermissionDenied:
            return render(request, "identity/accept_invitation.html", {
                "error": "دعوت معتبر نیست یا مشخصات حساب با دعوت تطبیق ندارد."
            }, status=403)
        return redirect("identity:select_branch")
    return render(request, "identity/accept_invitation.html")

@login_required
def platform_aggregate_access(request):
    if not has_permission(request.user, "platform.aggregate_report.grant"):
        return HttpResponseForbidden("مجوز مدیریت دسترسی گزارش تجمیعی لازم است.")

    from django.db.models import Q, F
    accountant_memberships = CompanyMembership.objects.filter(
        status=CompanyMembership.Status.ACTIVE,
        role_assignments__role__code="accountant",
        role_assignments__role__scope=Role.Scope.BRANCH,
        role_assignments__role__is_active=True,
        role_assignments__branch_membership__company_membership__status=CompanyMembership.Status.ACTIVE,
        role_assignments__branch_membership__company_membership__user__is_active=True,
        role_assignments__branch_membership__status=BranchMembership.Status.ACTIVE,
        role_assignments__branch_membership__branch__active=True,
        role_assignments__branch_membership__branch__company_id=F("company_id"),
        role_assignments__revoked_at__isnull=True,
    ).values("pk")
    eligible = CompanyMembership.objects.filter(status=CompanyMembership.Status.ACTIVE).filter(
        Q(pk__in=accountant_memberships)
        | Q(direct_permission_grants__permission__code="report.company_aggregate",
            direct_permission_grants__revoked_at__isnull=True)
    ).select_related("user", "company").distinct().order_by("user__username")

    if request.method == "POST":
        membership = get_object_or_404(eligible, pk=request.POST.get("membership_id"))
        action = request.POST.get("action")
        try:
            if action == "grant":
                grant_company_aggregate(actor=request.user, company_membership=membership)
                messages.success(request, "مجوز گزارش تجمیعی صادر شد.")
            elif action == "revoke":
                revoke_company_aggregate(actor=request.user, company_membership=membership)
                messages.success(request, "مجوز گزارش تجمیعی لغو شد.")
            else:
                return HttpResponseForbidden("عملیات نامعتبر است.")
        except PermissionDenied:
            return HttpResponseForbidden("عملیات مجاز نیست.")
        return redirect("identity:platform_aggregate_access")

    granted_ids = set(
        CompanyPermissionGrant.objects.filter(
            permission__code="report.company_aggregate",
            revoked_at__isnull=True,
            company_membership__in=eligible,
        ).values_list("company_membership_id", flat=True)
    )
    return render(request, "identity/platform_aggregate_access.html", {
        "memberships": eligible,
        "granted_ids": granted_ids,
    })
