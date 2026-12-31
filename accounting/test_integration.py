from datetime import date
from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Branch, FiscalYear, FiscalPeriod, Account, Journal, Party, Item
from .services import register_journal

class IntegrationTests(TestCase):
    def setUp(self):
        call_command("seed_demo",verbosity=0)
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()
    def test_jalali_journal_form(self):
        response=self.client.post(reverse("accounting:journal_create"), {
            "branch":self.branch.pk, "year":self.year.pk, "period":self.period.pk,
            "date":"۱۴۰۵/۰۱/۰۱", "debit_account":Account.objects.get(code="102").pk,
            "credit_account":Account.objects.get(code="400").pk,"amount":"100","description":"نمونه"})
        self.assertEqual(response.status_code,302)
        journal=Journal.objects.get()
        self.assertEqual(journal.financial_date,date(2026,3,21))
        self.assertEqual(self.client.get(response.url).status_code,200)
    def test_financial_pages(self):
        for name in ("financial_report","statements","catalog_home"):
            self.assertEqual(self.client.get(reverse("accounting:"+name)).status_code,200)
    def test_sale_form(self):
        response=self.client.post(reverse("accounting:operation_create"), {
            "kind":"sale","branch":self.branch.pk,"year":self.year.pk,"period":self.period.pk,
            "date":"۱۴۰۵/۰۱/۰۱","party":Party.objects.get().pk,"item":Item.objects.get().pk,
            "quantity":"2","unit_price":"100","discount":"0","tax":"0",
            "receivable":Account.objects.get(code="120").pk,"sales":Account.objects.get(code="400").pk})
        self.assertEqual(response.status_code,302)
        self.assertEqual(self.client.get(response.url).status_code,200)
