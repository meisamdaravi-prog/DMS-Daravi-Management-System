from django.core.management.base import BaseCommand, CommandError
from accounting.personal_settings import set_edit_days

class Command(BaseCommand):
    help = "Set the document edit window for an actor reference in the local preview."

    def add_arguments(self, parser):
        parser.add_argument("actor_reference")
        parser.add_argument("days",type=int)
        parser.add_argument("--changed-by",required=True)

    def handle(self, *args, **options):
        try:
            set_edit_days(options["actor_reference"],options["days"],options["changed_by"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("مهلت ویرایش ذخیره شد."))
