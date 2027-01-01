from django.test import TestCase
from django.core.management import call_command
from .models import FiscalYear,FiscalPeriod,Branch,Account
from .period_closing import register_opening,close_year,close_period
from .services import transition_journal,register_journal

class ClosingTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
        self.lines=[dict(account=Account.objects.get(code="102"),debit=100,credit=0),
                    dict(account=Account.objects.get(code="400"),debit=0,credit=100)]
    def test_opening_once(self):
        args=dict(year=self.year,period=self.period,branch=self.branch,lines=self.lines,actor="test")
        journal=register_opening(**args)
        self.assertEqual(journal.entry_kind,"opening")
        self.assertEqual(journal.financial_date,self.year.starts_on)
        with self.assertRaises(ValueError): register_opening(**args)
    def test_close_requires_final(self):
        j=register_journal(year=self.year,period=self.period,branch=self.branch,
            date=self.year.starts_on,lines=self.lines,actor="test")
        with self.assertRaises(ValueError): close_year(self.year.pk,"test")
        with self.assertRaises(ValueError): close_period(self.period.pk,"test")
        transition_journal(j.pk,"approved","approver")
        transition_journal(j.pk,"final","test")
        close_year(self.year.pk,"test")
        self.year.refresh_from_db()
        self.period.refresh_from_db()
        self.assertTrue(self.year.closed and self.period.closed)

    def test_opening_and_period_movement(self):
        from datetime import timedelta
        from .balances import balance_rows
        opening=register_opening(year=self.year,period=self.period,branch=self.branch,lines=self.lines,actor="test")
        transition_journal(opening.pk,"approved","approver")
        movement=register_journal(year=self.year,period=self.period,branch=self.branch,
            date=self.year.starts_on+timedelta(days=10),lines=self.lines,actor="test")
        transition_journal(movement.pk,"approved","approver")
        columns,rows=balance_rows(mode="trial",year=self.year,start=self.year.starts_on+timedelta(days=5))
        cash=next(row for row in rows if row[0]=="102")
        self.assertEqual(cash[2:],("100","0","100","0","200","0"))

