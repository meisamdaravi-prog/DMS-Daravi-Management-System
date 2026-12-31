from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.core.management import call_command
from .personal_settings import edit_days_for, set_edit_days
from .appearance import preferences, save_preferences
from .models import Account, Branch, FiscalPeriod, FiscalYear
from .services import register_journal
from .revisions import void_manual_journal

class PersonalSettingsTests(TestCase):
    def test_separate_preferences(self):
        save_preferences("first",{"theme":"gold","font_size":"large","density":"compact"})
        save_preferences("second",{"theme":"gray","font_size":"small","density":"normal"})
        self.assertEqual(preferences("first").theme,"gold")
        self.assertEqual(preferences("second").theme,"gray")
        self.assertEqual(edit_days_for("first"),3)
        set_edit_days("first",5,"operator")
        self.assertEqual(edit_days_for("first"),5)
        self.assertEqual(edit_days_for("second"),3)

    def test_invalid_days(self):
        for value in (-1,46,True):
            with self.assertRaises(ValueError): set_edit_days("first",value,"operator")

    def test_window_uses_actor_setting(self):
        call_command("seed_demo",verbosity=0)
        year=FiscalYear.objects.get()
        journal=register_journal(year=year,period=FiscalPeriod.objects.get(),branch=Branch.objects.get(),
            date=year.starts_on,actor="first",lines=[
            dict(account=Account.objects.get(code="102"),debit=100,credit=0),
            dict(account=Account.objects.get(code="400"),debit=0,credit=100)])
        from .models import Journal
        Journal.objects.filter(pk=journal.pk).update(registered_at=timezone.now()-timedelta(days=4))
        with self.assertRaises(ValueError): void_manual_journal(pk=journal.pk,actor="first",reason="test")
        set_edit_days("first",5,"operator")
        void_manual_journal(pk=journal.pk,actor="first",reason="test")
        journal.refresh_from_db()
        self.assertEqual(journal.status,"void")

    def test_zero_disables_revision(self):
        from .revisions import check_window
        set_edit_days("first",0,"operator")
        with self.assertRaises(ValueError): check_window(timezone.now(),edit_days_for("first"))
