from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Branch,FiscalYear,FiscalPeriod,Account
from .services import register_journal,transition_journal
from .report_center import run_report

class CenterTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.branch=Branch.objects.get()
        a=Account.objects.get(code="102")
        b=Account.objects.get(code="400")
        j=register_journal(year=self.year,period=FiscalPeriod.objects.get(),branch=self.branch,
            date=self.year.starts_on,actor="test",lines=[dict(account=a,debit=100,credit=0),
            dict(account=b,debit=0,credit=100)])
        transition_journal(j.pk,"approved","approver")
    def test_trial_and_journal(self):
        _,rows=run_report(mode="trial",year=self.year)
        self.assertEqual(len(rows),2)
        _,journals=run_report(mode="journal",year=self.year)
        self.assertEqual(journals[0][-2:],("100","100"))
    def test_treasury_and_filter(self):
        _,rows=run_report(mode="treasury",year=self.year)
        self.assertEqual(len(rows),1)
        _,rows=run_report(mode="ledger",year=self.year,account=Account.objects.get(code="102"))
        self.assertEqual(len(rows),1)
    def test_center_web(self):
        response=self.client.get(reverse("accounting:report_center"),{"mode":"trial","year":self.year.pk})
        self.assertContains(response,"گردش بدهکار")
