from django.core.exceptions import PermissionDenied
from django.test import TestCase

from mfa.ip_throttle import enforce_ip_limit
from mfa.models import MFAIPThrottle


class MFAIPThrottleTests(TestCase):
    def test_limit_is_enforced_per_ip_and_action_without_storing_raw_ip(self):
        ip = "203.0.113.17"
        enforce_ip_limit(client_ip=ip, action="login_attempt", limit=2)
        enforce_ip_limit(client_ip=ip, action="login_attempt", limit=2)
        with self.assertRaises(PermissionDenied):
            enforce_ip_limit(client_ip=ip, action="login_attempt", limit=2)

        enforce_ip_limit(client_ip="203.0.113.18", action="login_attempt", limit=2)
        buckets = MFAIPThrottle.objects.filter(action="login_attempt")
        self.assertEqual(buckets.count(), 2)
        self.assertTrue(all(ip not in bucket.bucket_key for bucket in buckets))
        self.assertEqual(buckets.filter(request_count=2).count(), 1)

    def test_missing_ip_fails_closed(self):
        with self.assertRaises(PermissionDenied):
            enforce_ip_limit(client_ip="", action="login_attempt", limit=30)
