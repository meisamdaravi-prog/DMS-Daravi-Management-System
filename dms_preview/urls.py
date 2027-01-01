from django.urls import include, path

urlpatterns = [
    path("identity/", include("identity.urls")),
    path("mfa/", include("mfa.urls")),
    path("", include("accounting.urls")),
]
