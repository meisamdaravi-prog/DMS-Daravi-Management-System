from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Branch,FiscalYear,FiscalPeriod,Account
from .services import register_journal

class PrintTests(TestCase):
    def test_journal_print(self):
        call_command("seed_demo",verbosity=0)
        year=FiscalYear.objects.get()
        j=register_journal(year=year,period=FiscalPeriod.objects.get(),branch=Branch.objects.get(),
            date=year.starts_on,actor="test",lines=[
            dict(account=Account.objects.get(code="102"),debit=100,credit=0),
            dict(account=Account.objects.get(code="400"),debit=0,credit=100)])
        response=self.client.get(reverse("accounting:journal_print",args=[j.pk]))
        self.assertContains(response,"شرکت نمونه")
        self.assertContains(response,"0000001")
