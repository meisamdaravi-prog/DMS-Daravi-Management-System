from datetime import date
from django.test import TestCase
from django.urls import reverse
from .calendar import JalaliDateField, jalali_text
from .master_views import model_form
from .models import FiscalYear, Account, Company, Branch
from .financial_statements import statements
from .services import register_journal, transition_journal
from .models import FiscalPeriod

class MasterTests(TestCase):
    def test_jalali_round_trip(self):
        value = JalaliDateField().clean("۱۴۰۵/۰۱/۰۱")
        self.assertEqual(value,date(2026,3,21))
        self.assertEqual(jalali_text(value),"1405/01/01")
    def test_overlapping_year_rejected(self):
        FiscalYear.objects.create(name="a",starts_on=date(2026,3,21),ends_on=date(2027,3,20))
        form = model_form("year")({"name":"b","starts_on":"۱۴۰۵/۰۲/۰۱","ends_on":"۱۴۰۶/۰۱/۰۱"})
        self.assertFalse(form.is_valid())
    def test_catalog_page(self):
        self.assertEqual(self.client.get(reverse("accounting:catalog_home")).status_code,200)
    def test_statements(self):
        c=Company.objects.create(name="شرکت")
        b=Branch.objects.create(company=c,code="1",name="شعبه")
        y=FiscalYear.objects.create(name="سال",starts_on=date(2026,3,21),ends_on=date(2027,3,20))
        p=FiscalPeriod.objects.create(year=y,name="دوره",starts_on=y.starts_on,ends_on=y.ends_on)
        a=Account.objects.create(code="1",name="صندوق",level=3,category="asset")
        r=Account.objects.create(code="2",name="درآمد",level=3,category="revenue")
        j=register_journal(year=y,period=p,branch=b,date=y.starts_on,actor="test",
            lines=[dict(account=a,debit=100,credit=0),dict(account=r,debit=0,credit=100)])
        transition_journal(j.pk,"approved","approver")
        result=statements(year=y)
        self.assertEqual(result["profit"],100)
        self.assertEqual(result["difference"],0)
