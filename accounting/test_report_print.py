from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import FiscalYear, Unit, Item
from .master_delete import delete_unused

class ReportPrintTests(TestCase):
    def test_stream_print(self):
        call_command("seed_demo",verbosity=0)
        year=FiscalYear.objects.get()
        response=self.client.get(reverse("accounting:report_center_print"),{"mode":"trial","year":year.pk})
        self.assertEqual(response.status_code,200)
        self.assertIn("شرکت نمونه",b"".join(response.streaming_content).decode())
    def test_used_unit_is_deactivated_and_historical_item_is_preserved(self):
        call_command("seed_demo",verbosity=0)
        unit = Unit.objects.get()
        item = Item.objects.filter(unit=unit).first()
        self.assertIsNotNone(item)
        self.assertTrue(delete_unused("unit", unit.pk, actor_reference="test:admin"))
        unit.refresh_from_db()
        item.refresh_from_db()
        self.assertFalse(unit.active)
        self.assertEqual(item.unit_id, unit.pk)
        self.assertTrue(Unit.objects.filter(pk=unit.pk).exists())

    def test_unused_unit_is_deactivated_not_physically_deleted(self):
        unit = Unit.objects.create(name="واحد")
        pk = unit.pk
        self.assertTrue(delete_unused("unit", pk, actor_reference="test:admin"))
        unit.refresh_from_db()
        self.assertFalse(unit.active)
        self.assertTrue(Unit.objects.filter(pk=pk).exists())
