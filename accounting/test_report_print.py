from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import FiscalYear, Unit, Item
from .master_delete import delete_unused
from django.db.models.deletion import ProtectedError

class ReportPrintTests(TestCase):
    def test_stream_print(self):
        call_command("seed_demo",verbosity=0)
        year=FiscalYear.objects.get()
        response=self.client.get(reverse("accounting:report_center_print"),{"mode":"trial","year":year.pk})
        self.assertEqual(response.status_code,200)
        self.assertIn("شرکت نمونه",b"".join(response.streaming_content).decode())
    def test_used_unit_not_deleted(self):
        call_command("seed_demo",verbosity=0)
        with self.assertRaises(ProtectedError):
            delete_unused("unit",Unit.objects.get().pk)
    def test_unused_unit_deleted(self):
        unit=Unit.objects.create(name="واحد")
        pk=unit.pk
        delete_unused("unit",pk)
        self.assertFalse(Unit.objects.filter(pk=pk).exists())
