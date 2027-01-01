from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from accounting.personal_settings import set_edit_days

class Command(BaseCommand):
    help = "Set the document edit window for an actor reference in the local preview."

    def add_arguments(self, parser):
        parser.add_argument("actor_reference")
        parser.add_argument("days",type=int)
        parser.add_argument("--changed-by",required=True)
        parser.add_argument("--allow-local-preview", action="store_true")

    def handle(self, *args, **options):
        test_mode = getattr(settings, "DMS_TEST_MODE", False)
        local_preview = (
            options["allow_local_preview"]
            and settings.DEBUG
            and not getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True)
        )
        if not (test_mode or local_preview):
            raise CommandError(
                "Refusing to change the edit window. This command requires --allow-local-preview, "
                "DEBUG=True and DMS_ENFORCE_ACCESS_CONTROL=False."
            )
        try:
            set_edit_days(options["actor_reference"],options["days"],options["changed_by"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("مهلت ویرایش ذخیره شد."))
