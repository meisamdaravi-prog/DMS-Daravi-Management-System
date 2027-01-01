from django.urls import path
from . import views, platform_views

app_name = "mfa"
urlpatterns = [
    path("login/challenge/", views.login_challenge, name="login_challenge"),
    path("security/", views.security_settings, name="security_settings"),
    path("security/mfa/", views.update_user_mfa, name="update_user_mfa"),
    path("email/verify/start/", views.start_email_verification, name="start_email_verification"),
    path("email/verify/confirm/", views.confirm_email_verification, name="confirm_email_verification"),
    path("bale/link/start/", views.start_bale_link, name="start_bale_link"),
    path("platform/channels/", platform_views.channel_configuration, name="channel_configuration"),
]
