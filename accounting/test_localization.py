from django.test import TestCase
from django.urls import reverse

class LocalizationTests(TestCase):
    def test_language_switch_and_dashboard(self):
        self.client.get(reverse("accounting:choose_language",args=["en"]))
        response=self.client.get(reverse("accounting:dashboard"))
        self.assertContains(response,'lang="en" dir="ltr"')
        self.assertContains(response,"Financial dashboard")
        self.client.get(reverse("accounting:choose_language",args=["fa"]))
        response=self.client.get(reverse("accounting:dashboard"))
        self.assertContains(response,'lang="fa" dir="rtl"')

    def test_guides(self):
        for lang in ("fa","en"):
            for fmt,content in (("html","text/html"),("txt","text/plain"),("pdf","application/pdf")):
                response=self.client.get(reverse("accounting:guide",args=[lang,fmt]))
                self.assertEqual(response.status_code,200)
                self.assertTrue(response["Content-Type"].startswith(content))
                if response.streaming: b"".join(response.streaming_content)
        self.assertEqual(self.client.get(reverse("accounting:guide",args=["xx","pdf"])).status_code,404)

    def test_english_core_pages(self):
        self.client.get(reverse("accounting:choose_language",args=["en"]))
        names=["dashboard","journals","operations","catalog_home","chart_install","setup_checklist",
               "appearance_settings","journal_compose","invoice_compose","operation_create",
               "report_center","statements","financial_report","reconciliation","invoice_balances"]
        for name in names:
            with self.subTest(page=name):
                response=self.client.get(reverse("accounting:"+name))
                self.assertEqual(response.status_code,200)
                self.assertContains(response,'lang="en" dir="ltr"')