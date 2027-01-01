from django.urls import include, path

urlpatterns = [path("identity/", include("identity.urls")), path("", include("accounting.urls"))]
