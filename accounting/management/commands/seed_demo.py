from datetime import date
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from accounting.models import Company, Branch, FiscalYear, FiscalPeriod, Account, Detail, Party, Unit, Item

class Command(BaseCommand):
    help = "Create sample business data for an explicitly enabled local preview."

    def add_arguments(self, parser):
        parser.add_argument("--allow-local-preview", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        test_mode = getattr(settings, "DMS_TEST_MODE", False)
        local_preview = (
            options["allow_local_preview"]
            and settings.DEBUG
            and not getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True)
        )
        if not (test_mode or local_preview):
            raise CommandError(
                "Refusing to seed demo data. This command requires --allow-local-preview, "
                "DEBUG=True and DMS_ENFORCE_ACCESS_CONTROL=False."
            )
        company, _ = Company.objects.get_or_create(name="شرکت نمونه")
        Branch.objects.get_or_create(company=company, code="001", defaults={"name":"مرکزی"})
        year, _ = FiscalYear.objects.get_or_create(name="۱۴۰۵", defaults={"starts_on":date(2026,3,21),"ends_on":date(2027,3,20)})
        FiscalPeriod.objects.get_or_create(year=year, name="دوره نمونه", defaults={"starts_on":year.starts_on,"ends_on":year.ends_on})
        from accounting.chart_template import install_chart
        from accounting.models import PostingDefaults
        accounts=install_chart()
        PostingDefaults.objects.get_or_create(company=company,defaults={
            "receivable":accounts["120"],"payable":accounts["200"],"sales":accounts["400"],
            "purchases":accounts["500"],"input_tax":accounts["130"],
            "output_tax":accounts["230"],"expense":accounts["600"]})
        party, _ = Party.objects.get_or_create(code="P001", defaults={"name":"طرف نمونه"})
        detail = party.detail
        if detail is None:
            detail = Detail.objects.create(name=party.name)
            party.detail = detail
            party.save(update_fields=["detail"])
        detail.accounts.add(*Account.objects.filter(code__in=["120","200"]))
        unit, _ = Unit.objects.get_or_create(name="عدد")
        Item.objects.get_or_create(code="I001", defaults={"name":"کالای نمونه","unit":unit})
        self.stdout.write("Sample data ready.")
