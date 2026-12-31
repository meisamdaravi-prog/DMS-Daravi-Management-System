from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Account,Company,PostingDefaults
from .chart_template import install_chart
from .posting_defaults import defaults_for

class DefaultsTests(TestCase):
    def test_chart_hierarchy_and_repeat(self):
        install_chart()
        install_chart()
        leaf=Account.objects.get(code="102")
        self.assertEqual((leaf.level,leaf.parent.level,leaf.parent.parent.level),(3,2,1))
        self.assertEqual(Account.objects.filter(code="102").count(),1)
    def test_defaults_saved(self):
        call_command("seed_demo",verbosity=0)
        company=Company.objects.get()
        self.assertEqual(defaults_for(company)["sales"].code,"400")
        self.assertEqual(self.client.get(reverse("accounting:posting_settings")).status_code,200)
    def test_chart_conflict(self):
        Account.objects.create(code="1",name="ناسازگار",level=3)
        with self.assertRaises(ValueError): install_chart()
