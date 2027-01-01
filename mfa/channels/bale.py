import json
import re
import urllib.error
import urllib.parse
import urllib.request

from django.core.exceptions import ImproperlyConfigured

from mfa.crypto import decrypt_secret
from mfa.models import MFAChannelConfiguration


class BaleAPIError(Exception):
    def __init__(self, code=None, description="Bale API request failed"):
        self.code = code
        super().__init__(description)


def get_bale_config():
    config = MFAChannelConfiguration.objects.filter(channel="bale", is_enabled=True).first()
    if not config or not config.encrypted_bot_token:
        raise ImproperlyConfigured("Bale OTP channel is not configured.")
    return config, decrypt_secret(config.encrypted_bot_token)


def call_bale(method, payload=None, *, timeout=15):
    config, token = get_bale_config()
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9:_-]{20,256}", token):
        raise ImproperlyConfigured("Stored Bale Bot Token has an invalid format.")
    if not isinstance(method, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,40}", method):
        raise ValueError("Invalid Bale API method.")
    url = f"https://tapi.bale.ai/bot{token}/{method}"
    data = urllib.parse.urlencode(payload or {}).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_response = response.read(1_048_577)
            if len(raw_response) > 1_048_576:
                raise BaleAPIError(description="Bale API response exceeded the size limit.")
            result = json.loads(raw_response.decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, UnicodeDecodeError) as exc:
        # Never include the request URL: it contains the Bot Token.
        raise BaleAPIError(description="Bale API is temporarily unavailable.") from None
    if not isinstance(result, dict) or not result.get("ok"):
        code = result.get("error_code") if isinstance(result, dict) else None
        raise BaleAPIError(code=code)
    return result.get("result")


def send_otp(*, destination, code, purpose):
    text = (
        f"کد یک‌بارمصرف سامانه جامع مدیریت دراوی: {code}\n"
        f"کاربرد: {purpose}\nاعتبار: ۵ دقیقه\n"
        "این کد را در اختیار هیچ‌کس قرار ندهید."
    )
    return call_bale("sendMessage", {"chat_id": destination, "text": text})
