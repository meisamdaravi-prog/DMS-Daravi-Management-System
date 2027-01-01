from datetime import date
from django.test import TestCase
from .models import Company, Branch, FiscalYear, FiscalPeriod, Account, Journal, JournalLine
from .services import register_journal, transition_journal, official_lines


class JournalTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="نمونه")
        self.branch = Branch.objects.create(company=company, code="1", name="مرکزی")
        self.year = FiscalYear.objects.create(name="1405", starts_on=date(2026, 3, 21), ends_on=date(2027, 3, 20))
        self.period = FiscalPeriod.objects.create(year=self.year, name="دوره اول", starts_on=self.year.starts_on, ends_on=self.year.ends_on)
        self.a = Account.objects.create(code="102", name="صندوق", level=3)
        self.b = Account.objects.create(code="300", name="سرمایه", level=3)

    def register(self, amount=100):
        return register_journal(year=self.year, period=self.period, branch=self.branch,
            date=self.year.starts_on, actor="tester",
            lines=[{"account": self.a, "debit": amount, "credit": 0},
                   {"account": self.b, "debit": 0, "credit": 100}])

    def test_registration_and_approval(self):
        journal = self.register()
        self.assertEqual(journal.number, 1)
        self.assertEqual(official_lines().count(), 0)
        transition_journal(journal.pk, "approved", "approver")
        self.assertEqual(official_lines().count(), 2)
        transition_journal(journal.pk, "final", "approver")
        with self.assertRaises(ValueError):
            transition_journal(journal.pk, "approved", "approver")

    def test_creator_cannot_approve_own_journal(self):
        journal = self.register()
        with self.assertRaises(ValueError):
            transition_journal(journal.pk, "approved", "tester")
        journal.refresh_from_db()
        self.assertEqual(journal.status, "registered")
        self.assertEqual(official_lines().count(), 0)

    def test_unbalanced_rejected(self):
        with self.assertRaises(ValueError):
            self.register(99)
        self.assertEqual(Journal.objects.count(), 0)

    def test_closed_period_rejected(self):
        self.period.closed = True
        self.period.save()
        with self.assertRaises(ValueError):
            self.register()

    def test_yearly_numbering(self):
        self.assertEqual(self.register().number, 1)
        self.assertEqual(self.register().number, 2)
        year = FiscalYear.objects.create(name="1406", starts_on=date(2027, 3, 21), ends_on=date(2028, 3, 20))
        period = FiscalPeriod.objects.create(year=year, name="دوره", starts_on=year.starts_on, ends_on=year.ends_on)
        journal = register_journal(year=year, period=period, branch=self.branch, date=year.starts_on,
            actor="tester", lines=[{"account": self.a, "debit": 100, "credit": 0},
                                  {"account": self.b, "debit": 0, "credit": 100}])
        self.assertEqual(journal.number, 1)
