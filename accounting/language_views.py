from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect

def choose_language(request, code):
    if code not in dict(settings.LANGUAGES):
        raise Http404
    response = redirect("accounting:dashboard")
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, code, max_age=31536000, samesite="Lax")
    return response
