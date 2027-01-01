from django.test import TestCase
from django.core.management import call_command
from decimal import Decimal
from .models import Account,Branch,FiscalYear,FiscalPeriod,Party,Item
from .operations import register_operation
from .services import transition_journal,official_lines
from .settlements import allocate
from .reports import trial,party_ledger
from .reconciliation import reconcile

class FinancialAcceptanceTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
        self.party=Party.objects.get()
        self.item=Item.objects.get()
        self.accounts={k:Account.objects.get(code=v) for k,v in {
            "receivable":"120","payable":"200","sales":"400","purchases":"500",
            "output_tax":"230","input_tax":"130","cash":"102"}.items()}
        self.common=dict(year=self.year,period=self.period,branch=self.branch,date=self.year.starts_on,
                         actor="test",party=self.party,mapping=self.accounts)
    def approve(self,doc):
        transition_journal(doc.journals.get().pk,"approved","approver")
    def test_sale_receipts_and_balances(self):
        sale=register_operation(**self.common,kind="sale",header_discount=100,
            items=[dict(item=self.item,quantity=2,unit_price=500,tax_rate=10)])
        self.assertEqual(sale.total,Decimal(990))
        self.assertEqual(official_lines().count(),0)
        self.approve(sale)
        first=register_operation(**self.common,kind="receipt",amount=400,settlement_account=self.accounts["cash"])
        second=register_operation(**self.common,kind="receipt",amount=590,settlement_account=self.accounts["cash"])
        allocate(payment_id=first.pk,invoice_id=sale.pk,amount=400,actor="test")
        allocate(payment_id=second.pk,invoice_id=sale.pk,amount=590,actor="test")
        self.approve(first)
        self.approve(second)
        rows=party_ledger(year=self.year,party=self.party)
        self.assertEqual(sum(r.debit-r.credit for r in rows),0)
        balances={r["account__code"]:r for r in trial(year=self.year)}
        self.assertEqual(balances["102"]["debit_balance"],990)
        self.assertEqual(reconcile(self.year),[])
    def test_purchase_payment(self):
        purchase=register_operation(**self.common,kind="purchase",
            items=[dict(item=self.item,quantity=1,unit_price=1000,tax_rate=10)])
        payment=register_operation(**self.common,kind="payment",amount=1100,settlement_account=self.accounts["cash"])
        allocate(payment_id=payment.pk,invoice_id=purchase.pk,amount=1100,actor="test")
        self.approve(purchase)
        self.approve(payment)
        self.assertEqual(sum(r.debit-r.credit for r in party_ledger(year=self.year,party=self.party)),0)
        self.assertEqual(reconcile(self.year),[])
