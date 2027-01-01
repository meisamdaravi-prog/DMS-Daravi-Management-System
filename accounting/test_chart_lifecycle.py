from django.test import TestCase
from django.core.management import call_command
from django.urls import reverse
from .models import Account, Detail, Party, FiscalYear, FiscalPeriod, Branch, DocumentEvent
from .master_views import model_form
from .master_delete import delete_unused
from .services import register_journal, transition_journal

class ChartLifecycleTests(TestCase):
    def setUp(self):
        call_command("seed_demo", verbosity=0)
        self.bank=Account.objects.get(code="101")
        self.sales=Account.objects.get(code="400")
        self.year=FiscalYear.objects.get()
        self.period=FiscalPeriod.objects.get()
        self.branch=Branch.objects.get()

    def account_form(self, account, **changes):
        account.refresh_from_db()
        data={"code":account.code,"name":account.name,"level":account.level,
              "parent":account.parent_id or "","category":account.category,
              "is_treasury":"on" if account.is_treasury else "",
              "active":"on" if account.active else ""}
        data.update(changes)
        return model_form("account")(data,instance=account)

    def journal(self, detail=None):
        return register_journal(year=self.year,period=self.period,branch=self.branch,
            date=self.year.starts_on,actor="test",lines=[
                dict(account=self.bank,detail=detail,debit=100,credit=0),
                dict(account=self.sales,debit=0,credit=100)])

    def test_parent_and_default_cannot_be_deleted_or_disabled(self):
        group=Account.objects.get(code="1")
        sales=self.sales
        for account in (group,sales):
            with self.assertRaises(ValueError): delete_unused("account",account.pk,actor_reference="test:admin")
            self.assertFalse(self.account_form(account,active="").is_valid())

    def test_pending_posting_blocks_disable_and_structure_change(self):
        journal=self.journal()
        self.assertFalse(self.account_form(self.bank,active="").is_valid())
        self.assertFalse(self.account_form(self.bank,is_treasury="").is_valid())
        transition_journal(journal.pk,"approved","approver")
        transition_journal(journal.pk,"final","test")
        form=self.account_form(self.bank,active="")
        self.assertTrue(form.is_valid(),form.errors)
        form.save()
        self.bank.refresh_from_db()
        self.assertFalse(self.bank.active)
        with self.assertRaises(ValueError): delete_unused("account",self.bank.pk,actor_reference="test:admin")
        self.assertEqual(journal.lines.count(),2)

    def test_detail_link_with_history_cannot_be_removed(self):
        detail=Party.objects.get().detail
        self.bank.details.add(detail)
        self.journal(detail)
        remaining=detail.accounts.exclude(pk=self.bank.pk)
        form=model_form("detail")({"name":detail.name,"active":"on",
            "accounts":list(remaining.values_list("pk",flat=True))},instance=detail)
        self.assertFalse(form.is_valid())
        form=model_form("detail")({"name":detail.name,"accounts":list(detail.accounts.values_list("pk",flat=True))},instance=detail)
        self.assertFalse(form.is_valid())

    def test_unused_account_delete_and_edit_history(self):
        parent=Account.objects.get(code="60")
        account=Account.objects.create(code="601",name="جدید",level=3,parent=parent,category="expense")
        url=reverse("accounting:catalog_edit",args=["account",account.pk])
        response=self.client.post(url,{"code":"601","name":"نام جدید","level":3,
            "parent":parent.pk,"category":"expense","active":"on"})
        self.assertEqual(response.status_code,302)
        event=DocumentEvent.objects.get(object_type="account",object_id=account.pk)
        self.assertEqual(event.details["before"]["name"],"جدید")
        self.assertEqual(event.details["after"]["name"],"نام جدید")
        pk=account.pk
        delete_unused("account",pk,actor_reference="test:admin")
        account.refresh_from_db()
        self.assertFalse(account.active)
        self.assertTrue(Account.objects.filter(pk=pk).exists())
        event=DocumentEvent.objects.get(object_type="account",object_id=pk,action="master_deactivated")
        self.assertEqual(event.actor_reference,"test:admin")

    def test_tree_search_includes_ancestors(self):
        response=self.client.get(reverse("accounting:catalog_list",args=["account"]),{"q":"بانک"})
        self.assertContains(response,"نقد و بانک")
        self.assertContains(response,"دارایی")

    def test_posting_uses_current_account_state(self):
        Account.objects.filter(pk=self.bank.pk).update(active=False)
        with self.assertRaises(ValueError): self.journal()
