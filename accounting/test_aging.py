from django.test import TestCase
from django.core.management import call_command
from .models import Account,Branch,FiscalYear,FiscalPeriod,Party,Item
from .operations import register_operation
from .services import transition_journal
from .settlements import allocate
from .aging import invoice_balances

class AgingTests(TestCase):
    def test_pending_receipt_does_not_reduce_official_balance(self):
        call_command("seed_demo",verbosity=0)
        year=FiscalYear.objects.get()
        ar=Account.objects.get(code="120")
        common=dict(year=year,period=FiscalPeriod.objects.get(),branch=Branch.objects.get(),
            date=year.starts_on,actor="test",party=Party.objects.get(),
            mapping={"receivable":ar,"sales":Account.objects.get(code="400")})
        sale=register_operation(**common,kind="sale",items=[dict(item=Item.objects.get(),quantity=1,unit_price=100)])
        transition_journal(sale.journals.get().pk,"approved","approver")
        receipt=register_operation(**common,kind="receipt",amount=40,settlement_account=Account.objects.get(code="102"))
        allocate(payment_id=receipt.pk,invoice_id=sale.pk,amount=40,actor="test")
        self.assertEqual(invoice_balances(year=year)[0]["remaining"],100)
        transition_journal(receipt.journals.get().pk,"approved","approver")
        self.assertEqual(invoice_balances(year=year)[0]["remaining"],60)
