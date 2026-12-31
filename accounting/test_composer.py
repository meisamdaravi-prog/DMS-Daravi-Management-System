from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Account, Branch, FiscalYear, FiscalPeriod, Journal
from .operations import register_operation
from .revisions import revise_operation
from .models import Party, Item

class ComposerTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
        self.a=Account.objects.get(code="102")
        self.b=Account.objects.get(code="400")
    def test_multiline_create(self):
        response=self.client.post(reverse("accounting:journal_compose"),{
            "branch":self.branch.pk,"year":self.year.pk,"period":self.period.pk,
            "date":"۱۴۰۵/۰۱/۰۱","description":"افتتاحیه",
            "lines-TOTAL_FORMS":"2","lines-INITIAL_FORMS":"0","lines-MIN_NUM_FORMS":"2","lines-MAX_NUM_FORMS":"200",
            "lines-0-account":self.a.pk,"lines-0-debit":"100","lines-0-credit":"0",
            "lines-1-account":self.b.pk,"lines-1-debit":"0","lines-1-credit":"100"})
        self.assertEqual(response.status_code,302)
        self.assertEqual(Journal.objects.get().lines.count(),2)
    def test_operation_revision_keeps_number(self):
        party=Party.objects.get()
        mapping={"receivable":Account.objects.get(code="120"),"sales":self.b}
        args=dict(year=self.year,period=self.period,branch=self.branch,date=self.year.starts_on,
                  actor="test",kind="sale",party=party,mapping=mapping)
        doc=register_operation(**args,items=[dict(item=Item.objects.get(),quantity=1,unit_price=100)])
        revise_operation(pk=doc.pk,date=self.year.starts_on,actor="test",description="اصلاح",
            party=party,mapping=mapping,items=[dict(item=Item.objects.get(),quantity=2,unit_price=100)])
        doc.refresh_from_db()
        self.assertEqual((doc.number,doc.total),(1,200))
        self.assertEqual(doc.journals.get().lines.count(),2)
