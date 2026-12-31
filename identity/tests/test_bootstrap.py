from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase

from accounting.models import Company
from identity.access_models import (
    BootstrapRecord,
    BranchMembership,
    CompanyMembership,
    CompanySingleton,
    PlatformPermissionGrant,
    RoleAssignment,
)


STRONG_PASSWORD = "S0mething-Long-Strong!2026"


class BootstrapCommandTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Bootstrap Company")
        call_command("seed_rbac", apply=True, verbosity=0)
        User = get_user_model()
        self.platform_user = User.objects.create_user(
            username="platform-root", password=STRONG_PASSWORD
        )
        with mock.patch("builtins.input", return_value="YES"):
            call_command(
                "bootstrap_platform_senior_admin",
                username=self.platform_user.username,
                operator_reference="test-installation-operator",
                stdout=StringIO(),
            )

    def test_platform_bootstrap_grants_explicit_platform_permissions_without_staff_flags(self):
        self.platform_user.refresh_from_db()
        self.assertFalse(self.platform_user.is_staff)
        self.assertFalse(self.platform_user.is_superuser)
        self.assertEqual(
            PlatformPermissionGrant.objects.filter(user=self.platform_user, revoked_at__isnull=True).count(),
            7,
        )

    @mock.patch("getpass.getpass", return_value=STRONG_PASSWORD)
    def test_company_admin_bootstrap_is_atomic_and_creates_no_branch_role(self, _password):
        with mock.patch("builtins.input", return_value="YES"):
            call_command(
                "bootstrap_company_admin",
                username="first-company-admin",
                platform_actor=self.platform_user.username,
                operator_reference="test-installation-operator",
                stdout=StringIO(),
            )
        user = get_user_model().objects.get(username="first-company-admin")
        membership = CompanyMembership.objects.get(user=user, company=self.company)
        self.assertTrue(user.force_password_change)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(RoleAssignment.objects.filter(company_membership=membership).count(), 1)
        self.assertEqual(BranchMembership.objects.filter(company_membership=membership).count(), 0)
        self.assertTrue(BootstrapRecord.objects.filter(company=self.company, user=user).exists())
        self.assertEqual(CompanySingleton.objects.get(pk=1).company_id, self.company.pk)

    @mock.patch("getpass.getpass", return_value=STRONG_PASSWORD)
    def test_second_company_bootstrap_is_rejected_without_duplicate_admin(self, _password):
        with mock.patch("builtins.input", return_value="YES"):
            call_command(
                "bootstrap_company_admin",
                username="first-company-admin",
                platform_actor=self.platform_user.username,
                operator_reference="test-installation-operator",
                stdout=StringIO(),
            )
        with mock.patch("builtins.input", return_value="YES"):
            with self.assertRaises(CommandError):
                call_command(
                    "bootstrap_company_admin",
                    username="second-company-admin",
                    platform_actor=self.platform_user.username,
                    operator_reference="test-installation-operator",
                    stdout=StringIO(),
                )
        self.assertEqual(BootstrapRecord.objects.count(), 1)
        self.assertEqual(CompanyMembership.objects.filter(company=self.company).count(), 1)

    def test_existing_user_is_never_claimed_by_company_bootstrap(self):
        get_user_model().objects.create_user(username="already-exists", password=STRONG_PASSWORD)
        with self.assertRaises(CommandError):
            call_command(
                "bootstrap_company_admin",
                username="already-exists",
                platform_actor=self.platform_user.username,
                operator_reference="test-installation-operator",
                stdout=StringIO(),
            )
        self.assertFalse(BootstrapRecord.objects.exists())

    @mock.patch("getpass.getpass", return_value="weak")
    def test_weak_password_does_not_create_any_bootstrap_records(self, _password):
        with self.assertRaises(CommandError):
            call_command(
                "bootstrap_company_admin",
                username="weak-password-admin",
                platform_actor=self.platform_user.username,
                operator_reference="test-installation-operator",
                stdout=StringIO(),
            )
        self.assertFalse(BootstrapRecord.objects.exists())
        self.assertFalse(get_user_model().objects.filter(username="weak-password-admin").exists())


class ConcurrentBootstrapTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.company = Company.objects.create(name="Concurrent Bootstrap Company")
        call_command("seed_rbac", apply=True, verbosity=0)
        User = get_user_model()
        self.platform_user = User.objects.create_user(
            username="concurrent-platform-root", password=STRONG_PASSWORD
        )
        with mock.patch("builtins.input", return_value="YES"):
            call_command(
                "bootstrap_platform_senior_admin",
                username=self.platform_user.username,
                operator_reference="test-concurrency-operator",
                stdout=StringIO(),
            )

    def test_concurrent_company_bootstrap_has_exactly_one_winner(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL advisory-lock concurrency test.")
        barrier = Barrier(2)

        def run(username):
            connections.close_all()
            try:
                with mock.patch("getpass.getpass", return_value=STRONG_PASSWORD):
                    with mock.patch("builtins.input", side_effect=lambda prompt: (barrier.wait(timeout=10), "YES")[1]):
                        try:
                            call_command(
                                "bootstrap_company_admin",
                                username=username,
                                platform_actor=self.platform_user.username,
                                operator_reference="test-concurrency-operator",
                                stdout=StringIO(),
                            )
                            return "success"
                        except CommandError:
                            return "rejected"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, ("concurrent-admin-a", "concurrent-admin-b")))
        self.assertEqual(results.count("success"), 1)
        self.assertEqual(results.count("rejected"), 1)
        self.assertEqual(BootstrapRecord.objects.count(), 1)
        self.assertEqual(CompanyMembership.objects.filter(company=self.company).count(), 1)
