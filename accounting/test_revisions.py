from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.core.management import call_command
from .models import Branch,FiscalYear,FiscalPeriod,Account,Journal,FinancialDocument,Party,Item
from .services import register_journal,transition_journal
from .operations import register_operation
from .revisions import revise_manual_journal,void_manual_journal,void_operation,check_window
from .settlements import allocate

class RevisionTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
        self.a=Account.objects.get(code="102")
        self.b=Account.objects.get(code="400")
        self.lines=[dict(account=self.a,debit=100,credit=0),dict(account=self.b,debit=0,credit=100)]
        self.args=dict(year=self.year,period=self.period,branch=self.branch,date=self.year.starts_on,actor="test")
    def test_edit_void_preserves_number(self):
        j=register_journal(**self.args,lines=self.lines)
        revise_manual_journal(pk=j.pk,date=self.year.starts_on,lines=self.lines,description="اصلاح",actor="test")
        void_manual_journal(pk=j.pk,reason="اشتباه",actor="test")
        j.refresh_from_db()
        self.assertEqual((j.number,j.status),(1,"void"))
    def test_approved_cannot_edit(self):
        j=register_journal(**self.args,lines=self.lines)
        transition_journal(j.pk,"approved","approver")
        with self.assertRaises(ValueError):
            void_manual_journal(pk=j.pk,reason="اشتباه",actor="test")
    def test_window(self):
        with self.assertRaises(ValueError): check_window(timezone.now()-timedelta(days=4),3)
        with self.assertRaises(ValueError): check_window(timezone.now(),46)
    def test_allocation_blocks_void(self):
        party=Party.objects.get()
        sale=register_operation(**self.args,kind="sale",party=party,
            items=[dict(item=Item.objects.get(),quantity=1,unit_price=100)],
            mapping={"receivable":Account.objects.get(code="120"),"sales":self.b})
        payment=register_operation(**self.args,kind="receipt",party=party,amount=100,
            settlement_account=self.a,mapping={"receivable":Account.objects.get(code="120")})
        allocate(payment_id=payment.pk,invoice_id=sale.pk,amount=60,actor="test")
        with self.assertRaises(ValueError): void_operation(pk=sale.pk,actor="test",reason="اشتباه")
        with self.assertRaises(ValueError): allocate(payment_id=payment.pk,invoice_id=sale.pk,amount=50,actor="test")
