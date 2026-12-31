from decimal import Decimal
from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Item,Account,Party,Branch,FiscalYear,FiscalPeriod,FinancialDocument
from .operations import invoice_rows

class InvoiceTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.item=Item.objects.get()
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
    def test_discount_distribution_and_tax(self):
        rows,total,tax=invoice_rows([
            dict(item=self.item,quantity=1,unit_price=100,discount=0,tax_rate=10),
            dict(item=self.item,quantity=1,unit_price=200,discount=0,tax_rate=10)],30)
        self.assertEqual([r["header_discount"] for r in rows],[10,20])
        self.assertEqual(tax,27)
        self.assertEqual(total,297)
    def test_rounding_preserves_discount(self):
        rows,_,_=invoice_rows([dict(item=self.item,quantity=1,unit_price=100,tax_rate=0) for _ in range(3)],2)
        self.assertEqual(sum(r["header_discount"] for r in rows),2)
    def test_excess_discount(self):
        with self.assertRaises(ValueError):
            invoice_rows([dict(item=self.item,quantity=1,unit_price=100)],101)
    def test_multiline_invoice_post(self):
        data={"kind":"sale","branch":self.branch.pk,"year":self.year.pk,"period":self.period.pk,
              "date":"۱۴۰۵/۰۱/۰۱","party":Party.objects.get().pk,"header_discount":"30",
              "receivable":Account.objects.get(code="120").pk,"sales":Account.objects.get(code="400").pk,
              "output_tax":Account.objects.get(code="230").pk,
              "items-TOTAL_FORMS":"2","items-INITIAL_FORMS":"0","items-MIN_NUM_FORMS":"1","items-MAX_NUM_FORMS":"200"}
        for n,price in enumerate((100,200)):
            data.update({f"items-{n}-item":self.item.pk,f"items-{n}-quantity":"1",
                f"items-{n}-unit_price":str(price),f"items-{n}-tax_rate":"10"})
        data["action"]="save"
        response=self.client.post(reverse("accounting:invoice_compose"),data)
        self.assertEqual(response.status_code,302)
        doc=FinancialDocument.objects.get()
        self.assertEqual(doc.total,Decimal(297))
        self.assertEqual(doc.items.count(),2)
        self.assertEqual(doc.journals.get().lines.count(),3)
