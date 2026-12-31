from django.test import TestCase
from django.urls import reverse

class PreviewWebTests(TestCase):
    def test_pages_render(self):
        for name in ["dashboard", "journals", "operations", "trial_balance", "operation_create", "journal_create"]:
            with self.subTest(name=name):
                response = self.client.get(reverse("accounting:" + name))
                self.assertEqual(response.status_code, 200)
