from django.test import TestCase
from django.urls import reverse
from .appearance import theme_value

class AppearanceTests(TestCase):
    def test_persistence(self):
        self.assertEqual(theme_value("local-preview"),"cream")
        self.client.post(reverse("accounting:save_appearance"),{"theme":"emerald"})
        self.assertEqual(theme_value("local-preview"),"emerald")
        self.assertContains(self.client.get(reverse("accounting:dashboard")),'data-theme="emerald"')
    def test_invalid_theme(self):
        self.client.post(reverse("accounting:save_appearance"),{"theme":"invalid"})
        self.assertEqual(theme_value("local-preview"),"cream")
    def test_separate_preferences(self):
        from .models import AppearancePreference
        AppearancePreference.objects.create(actor_reference="other",theme="gold")
        self.assertEqual(theme_value("local-preview"),"cream")

    def test_font_and_density(self):
        from .appearance import preferences
        self.client.post(reverse("accounting:save_appearance"),{"theme":"gold","font_size":"large","density":"compact"})
        obj=preferences("local-preview")
        self.assertEqual((obj.theme,obj.font_size,obj.density),("gold","large","compact"))
        self.assertContains(self.client.get(reverse("accounting:dashboard")),'data-density="compact"')
