from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .account_codes import combined_code, allocate_detail_code
from .models import Account, Detail, Party, NumberCounter
from .chart_template import install_chart
from .master_views import model_form

class ChartCodeTests(TestCase):
    def test_structure_and_display(self):
        accounts=install_chart()
        bank=accounts["101"]
        self.assertEqual((bank.parent.code,bank.parent.parent.code),("10","1"))
        self.assertEqual(combined_code("101","0000001"),"1101010000001")
        self.assertEqual(combined_code("101"),"1101010000000")

    def test_party_number_is_global_and_reused_across_accounts(self):
        install_chart()
        a=Party.objects.create(code="C1",name="مشتری")
        b=Party.objects.create(code="S1",name="تأمین‌کننده")
        self.assertEqual((a.detail.code,b.detail.code),("0000001","0000002"))
        a.detail.accounts.add(Account.objects.get(code="120"),Account.objects.get(code="200"))
        self.assertEqual(combined_code("120",a.detail.code),"1121200000001")
        self.assertEqual(combined_code("200",a.detail.code),"2202000000001")
        self.assertEqual(a.detail.accounts.count(),2)

    def test_counter_exhaustion(self):
        NumberCounter.objects.create(kind="detail",scope="",last_number=9999999)
        with self.assertRaises(ValueError): allocate_detail_code()

    def test_preview_does_not_install(self):
        response=self.client.get(reverse("accounting:chart_install"))
        self.assertContains(response,"بانک")
        self.assertFalse(Account.objects.exists())
        self.client.post(reverse("accounting:chart_install"))
        self.assertTrue(Account.objects.filter(code="101").exists())

    def test_invalid_parent_prefix(self):
        accounts=install_chart()
        form=model_form("account")({"code":"299","name":"آزمون","level":3,
            "parent":accounts["10"].pk,"category":"asset","active":True})
        self.assertFalse(form.is_valid())

    def test_existing_detail_number_initializes_counter(self):
        Detail.objects.create(code="0000042",name="قدیمی")
        self.assertEqual(allocate_detail_code(),"0000043")
