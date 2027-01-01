from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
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

    @override_settings(DMS_ENFORCE_ACCESS_CONTROL=False)
    def test_authenticated_users_have_isolated_appearance_preferences(self):
        User=get_user_model()
        first=User.objects.create_user(username="appearance-first",password="Test-Password-123!")
        second=User.objects.create_user(username="appearance-second",password="Test-Password-123!")

        self.client.force_login(first)
        self.client.post(reverse("accounting:save_appearance"),{"theme":"gold","font_size":"large","density":"compact"})
        self.assertContains(self.client.get(reverse("accounting:dashboard")),'data-theme="gold"')

        self.client.force_login(second)
        self.assertContains(self.client.get(reverse("accounting:dashboard")),'data-theme="cream"')
        self.client.post(reverse("accounting:save_appearance"),{"theme":"gray","font_size":"small","density":"normal"})
        self.assertContains(self.client.get(reverse("accounting:dashboard")),'data-theme="gray"')

        from .appearance import theme_value
        self.assertEqual(theme_value(f"user:{first.pk}"),"gold")
        self.assertEqual(theme_value(f"user:{second.pk}"),"gray")
