from django.urls import path

from . import views

app_name = "identity"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("password/change/", views.force_password_change, name="password_change"),
    path("branches/", views.select_branch, name="select_branch"),
    path("company-admin/", views.company_admin, name="company_admin"),
    path("platform/aggregate-access/", views.platform_aggregate_access, name="platform_aggregate_access"),
    path("branch-invite/", views.branch_invite, name="branch_invite"),
    path("invitation/accept/", views.accept_invitation, name="accept_invitation"),
]
