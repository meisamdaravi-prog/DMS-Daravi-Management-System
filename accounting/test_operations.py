from datetime import date
from django.test import TestCase
from .models import Company, Branch, FiscalYear, FiscalPeriod, Account, Detail, Party, Unit, Item, Journal, FinancialDocument
from .operations import register_operation
from .services import official_lines, transition_journal

class OperationTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="شرکت")
        self.branch = Branch.objects.create(company=company, code="1", name="مرکزی")
        self.year = FiscalYear.objects.create(name="1405", starts_on=date(2026,3,21), ends_on=date(2027,3,20))
        self.period = FiscalPeriod.objects.create(year=self.year, name="سال", starts_on=self.year.starts_on, ends_on=self.year.ends_on)
        self.ar = Account.objects.create(code="102", name="دریافتنی", level=3)
        self.sales = Account.objects.create(code="400", name="فروش", level=3)
        self.cash = Account.objects.create(code="101", name="صندوق", level=3)
        detail = Detail.objects.create(code="1", name="مشتری")
        detail.accounts.add(self.ar)
        self.party = Party.objects.create(code="1", name="مشتری", detail=detail)
        unit = Unit.objects.create(name="عدد")
        self.item = Item.objects.create(code="1", name="کالا", unit=unit)
        self.common = dict(branch=self.branch, year=self.year, period=self.period, date=self.year.starts_on, actor="tester", party=self.party, mapping={"receivable":self.ar,"sales":self.sales})

    def sale(self):
        return register_operation(**self.common, kind="sale",
          items=[dict(item=self.item, quantity=2, unit_price=100, discount=20)])

    def test_sale_and_settlement(self):
        sale = self.sale()
        self.assertEqual(sale.total, 180)
        journal = sale.journals.get()
        self.assertEqual(official_lines().count(), 0)
        transition_journal(journal.pk, "approved", "manager")
        self.assertEqual(official_lines().count(), 2)
        receipt = register_operation(**self.common, kind="receipt", amount=100,
                settlement_account=self.cash, allocations=[(sale.pk,100)])
        self.assertEqual(receipt.number, 1)
        self.assertEqual(sale.settlements.get().amount, 100)

    def test_overallocation_rolls_back(self):
        sale = self.sale()
        with self.assertRaises(ValueError):
            register_operation(**self.common, kind="receipt", amount=200,
                  settlement_account=self.cash, allocations=[(sale.pk,200)])
        self.assertEqual(FinancialDocument.objects.count(), 1)
        self.assertEqual(Journal.objects.count(), 1)
