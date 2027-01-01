from django.core.exceptions import ImproperlyConfigured


def get_channel(channel):
    if channel == "email":
        from . import email
        return email
    if channel == "bale":
        from . import bale
        return bale
    if channel == "sms":
        raise ImproperlyConfigured("SMS OTP is coming soon and is not enabled.")
    raise ImproperlyConfigured("Unsupported OTP delivery channel.")
