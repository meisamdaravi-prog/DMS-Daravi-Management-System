from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings

from accounting.models import Company, DocumentEvent


class LocalPreviewCommandSafetyTests(TestCase):
    @override_settings(DEBUG=False, DMS_ENFORCE_ACCESS_CONTROL=True, DMS_TEST_MODE=False)
    def test_seed_demo_is_blocked_outside_explicit_local_preview(self):
        before = Company.objects.count()
        with self.assertRaises(CommandError):
            call_command("seed_demo")
        self.assertEqual(Company.objects.count(), before)

    @override_settings(DEBUG=False, DMS_ENFORCE_ACCESS_CONTROL=True, DMS_TEST_MODE=False)
    def test_set_edit_days_is_blocked_outside_explicit_local_preview(self):
        before = DocumentEvent.objects.count()
        with self.assertRaises(CommandError):
            call_command("set_edit_days", "user:1", 5, changed_by="test-operator")
        self.assertEqual(DocumentEvent.objects.count(), before)

    @override_settings(DEBUG=False, DMS_ENFORCE_ACCESS_CONTROL=True, DMS_TEST_MODE=False)
    def test_local_preview_flag_alone_does_not_enable_commands_in_production_mode(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", allow_local_preview=True)
        with self.assertRaises(CommandError):
            call_command(
                "set_edit_days", "user:1", 5,
                changed_by="test-operator", allow_local_preview=True,
            )
