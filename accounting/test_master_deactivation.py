from django.test import TestCase

from accounting.master_delete import delete_unused
from accounting.models import Account, DocumentEvent, Item, Unit


class MasterDeactivationTests(TestCase):
    def test_item_is_deactivated_and_history_is_preserved(self):
        unit = Unit.objects.create(name="Lifecycle unit")
        item = Item.objects.create(code="LIFECYCLE-ITEM", name="Lifecycle item", unit=unit)
        self.assertTrue(delete_unused("item", item.pk, actor_reference="test-actor"))
        item.refresh_from_db()
        self.assertFalse(item.active)
        self.assertTrue(Item.objects.filter(pk=item.pk).exists())
        event = DocumentEvent.objects.get(
            object_type="item", object_id=item.pk, action="master_deactivated"
        )
        self.assertEqual(event.actor_reference, "test-actor")

    def test_account_is_deactivated_instead_of_physically_deleted(self):
        account = Account.objects.create(
            code="LIFECYCLE-ACCOUNT", name="Lifecycle account",
            level=3, category="asset",
        )
        self.assertTrue(delete_unused("account", account.pk, actor_reference="test-actor"))
        account.refresh_from_db()
        self.assertFalse(account.active)
        self.assertTrue(Account.objects.filter(pk=account.pk).exists())

    def test_unit_is_deactivated_and_cannot_be_physically_deleted(self):
        unit = Unit.objects.create(name="Archived unit")
        self.assertTrue(delete_unused("unit", unit.pk, actor_reference="test-actor"))
        unit.refresh_from_db()
        self.assertFalse(unit.active)
        self.assertTrue(Unit.objects.filter(pk=unit.pk).exists())
        event = DocumentEvent.objects.get(
            object_type="unit", object_id=unit.pk, action="master_deactivated"
        )
        self.assertEqual(event.actor_reference, "test-actor")

    def test_inactive_unit_cannot_be_selected_for_new_item(self):
        from accounting.master_views import model_form

        unit = Unit.objects.create(name="Inactive candidate", active=False)
        form = model_form("item")({
            "code": "NEW-WITH-INACTIVE-UNIT",
            "name": "New item",
            "unit": unit.pk,
            "active": "on",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("واحد غیرفعال", str(form.errors))
