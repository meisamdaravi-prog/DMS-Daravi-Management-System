from django.test import TestCase
from django.core.management import call_command
from .models import FiscalYear,Branch,FiscalPeriod,Account
from .services import register_journal
from .reconciliation import reconcile

class ReconciliationTests(TestCase):
    def test_detects_unbalanced_journal(self):
        call_command("seed_demo",verbosity=0)
        year=FiscalYear.objects.get()
        j=register_journal(year=year,period=FiscalPeriod.objects.get(),branch=Branch.objects.get(),
            date=year.starts_on,actor="test",lines=[
            dict(account=Account.objects.get(code="102"),debit=100,credit=0),
            dict(account=Account.objects.get(code="300"),debit=0,credit=100)])
        self.assertEqual(reconcile(year),[])
        j.lines.filter(debit__gt=0).update(debit=99)
        self.assertEqual(reconcile(year)[0][0:2],("journal",j.pk))
