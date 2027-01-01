import urllib.error
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from mfa.channels.bale import BaleAPIError, call_bale


class BaleAPIHardeningTests(SimpleTestCase):
    @patch("mfa.channels.bale.get_bale_config")
    def test_invalid_bot_token_is_rejected_before_network_call(self, mocked_config):
        mocked_config.return_value = (object(), "bad/token-with-invalid-path")
        with self.assertRaises(ImproperlyConfigured):
            call_bale("getMe")

    @patch("mfa.channels.bale.get_bale_config")
    def test_invalid_api_method_is_rejected(self, mocked_config):
        mocked_config.return_value = (object(), "12345678901234567890:valid_token")
        with self.assertRaises(ValueError):
            call_bale("../getMe")

    @patch("mfa.channels.bale.urllib.request.urlopen")
    @patch("mfa.channels.bale.get_bale_config")
    def test_oversized_api_response_is_rejected(self, mocked_config, mocked_open):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, size):
                return b"x" * size

        mocked_config.return_value = (object(), "12345678901234567890:valid_token")
        mocked_open.return_value = Response()
        with self.assertRaises(BaleAPIError):
            call_bale("getMe")

    @patch("mfa.channels.bale.urllib.request.urlopen")
    @patch("mfa.channels.bale.get_bale_config")
    def test_http_error_does_not_expose_bot_token(self, mocked_config, mocked_open):
        token = "12345678901234567890:secret_bot_token"
        mocked_config.return_value = (object(), token)
        mocked_open.side_effect = urllib.error.HTTPError(
            f"https://tapi.bale.ai/bot{token}/getMe", 401, "Unauthorized", {}, None
        )
        with self.assertRaises(BaleAPIError) as caught:
            call_bale("getMe")
        self.assertNotIn(token, str(caught.exception))
