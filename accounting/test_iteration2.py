from datetime import date
from tempfile import TemporaryDirectory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from .models import Company, Branch, FiscalYear, FiscalPeriod, Account
from .services import register_journal, transition_journal
from .corrections import register_correction
from .reports import trial, ledger
from .attachments import add_attachment

class IterationTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="نمونه")
        self.branch = Branch.objects.create(company=company,code="1",name="مرکزی")
        self.year = FiscalYear.objects.create(name="1405",starts_on=date(2026,3,21),ends_on=date(2027,3,20))
        self.period = FiscalPeriod.objects.create(year=self.year,name="سال",starts_on=self.year.starts_on,ends_on=self.year.ends_on)
        self.a = Account.objects.create(code="102",name="صندوق",level=3)
        self.b = Account.objects.create(code="400",name="درآمد",level=3)
        self.lines = [dict(account=self.a,debit=100,credit=0),dict(account=self.b,debit=0,credit=100)]
        self.args = dict(year=self.year,period=self.period,date=self.year.starts_on,actor="tester")
    def test_correction_is_pending_until_approval(self):
        original = register_journal(**self.args,branch=self.branch,lines=self.lines)
        transition_journal(original.pk,"approved","manager")
        transition_journal(original.pk,"final","manager")
        correction = register_correction(**self.args,original_id=original.pk,lines=self.lines,reason="اصلاح")
        self.assertEqual(len(ledger(year=self.year)),2)
        transition_journal(correction.pk,"approved","manager")
        self.assertEqual(len(ledger(year=self.year)),4)
        self.assertEqual(sum(r["debit_balance"] for r in trial(year=self.year)),200)
    def test_attachment_year_closed(self):
        journal = register_journal(**self.args,branch=self.branch,lines=self.lines)
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            upload = SimpleUploadedFile("receipt.pdf",b"%PDF-1.4",content_type="application/pdf")
            attachment = add_attachment(object_type="journal",object_id=journal.pk,upload=upload,actor="tester")
            self.assertEqual(attachment.year,self.year)
            self.year.closed = True
            self.year.save()
            with self.assertRaises(ValueError):
                add_attachment(object_type="journal",object_id=journal.pk,
                    upload=SimpleUploadedFile("other.pdf",b"%PDF"),actor="tester")
