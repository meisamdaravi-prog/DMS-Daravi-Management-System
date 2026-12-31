from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase


User = get_user_model()


class UserManagerTests(TestCase):
    def test_create_user_normalizes_username_and_email(self):
        user = User.objects.create_user(
            username="  Meisam.Daravi  ",
            password="a-strong-test-password-123",
            email="Meisam@EXAMPLE.COM",
        )
        self.assertEqual(user.username, "meisam.daravi")
        self.assertEqual(user.email, "Meisam@example.com")
        self.assertTrue(user.check_password("a-strong-test-password-123"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_username_is_case_insensitively_unique(self):
        User.objects.create_user(username="Operator", password="test-password-123")
        with self.assertRaises((IntegrityError, ValidationError)):
            User.objects.create_user(username="operator", password="test-password-123")

    def test_authentication_lookup_is_case_insensitive(self):
        user = User.objects.create_user(username="CaseUser", password="test-password-123")
        self.assertEqual(User.objects.get_by_natural_key("CASEUSER").pk, user.pk)

    def test_empty_username_is_rejected(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(username="   ", password="test-password-123")

    def test_non_ascii_or_invalid_username_is_rejected(self):
        with self.assertRaises(ValidationError):
            User.objects.create_user(username="کاربر-۱", password="test-password-123")

    def test_create_user_cannot_grant_staff_privileges(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(username="operator", is_staff=True)

    def test_superuser_requires_both_technical_flags(self):
        admin = User.objects.create_superuser(
            username="technical-admin", password="test-password-123"
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                username="invalid-admin", password="test-password-123", is_staff=False
            )

    def test_mobile_is_optional_but_canonical_when_supplied(self):
        user = User.objects.create_user(
            username="mobile-user", password="test-password-123", mobile="+989121234567"
        )
        self.assertEqual(user.mobile, "+989121234567")
        with self.assertRaises(ValidationError):
            invalid = User(username="bad-mobile", mobile="09121234567")
            invalid.full_clean()
