from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from django.db import connection, connections, close_old_connections
from django.test import TransactionTestCase
from django.core.management import call_command
from .models import Branch,FiscalYear,FiscalPeriod,Account,Journal
from .services import register_journal

@skipUnless(connection.vendor=="postgresql","PostgreSQL required")
class ConcurrentNumberTests(TransactionTestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
        self.debit=Account.objects.get(code="102")
        self.credit=Account.objects.get(code="300")
    def test_parallel_journal_numbers(self):
        year,period,branch,a,b,date=self.year.pk,self.period.pk,self.branch.pk,self.debit.pk,self.credit.pk,self.year.starts_on
        def register(_):
            close_old_connections()
            try:
                j=register_journal(year=FiscalYear.objects.get(pk=year),period=FiscalPeriod.objects.get(pk=period),
                    branch=Branch.objects.get(pk=branch),date=date,actor="test",lines=[
                        dict(account=Account.objects.get(pk=a),debit=100,credit=0),
                        dict(account=Account.objects.get(pk=b),debit=0,credit=100)])
                return j.number
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=4) as pool:
            numbers=list(pool.map(register,range(12)))
        self.assertEqual(sorted(numbers),list(range(1,13)))
        self.assertEqual(Journal.objects.count(),12)
