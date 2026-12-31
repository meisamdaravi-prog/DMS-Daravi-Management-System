from django.test import TestCase
from django.urls import reverse
from django.core.management import call_command

class SetupTests(TestCase):
    def test_checklist(self):
        self.assertContains(self.client.get(reverse("accounting:setup_checklist")),"راه‌اندازی اطلاعات مالی")
    def test_sample_complete(self):
        call_command("seed_demo",verbosity=0)
        response=self.client.get(reverse("accounting:setup_checklist"))
        self.assertEqual(response.context["complete"],5)
