from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.scenarios.services.catalog import load_catalog


class Command(BaseCommand):
    help = "Load or refresh the T01-T16 scenario catalog."

    def handle(self, *args, **options):
        try:
            count, revisions = load_catalog()
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        self.stdout.write(self.style.SUCCESS(f"{count} scenarios loaded; {revisions} new revisions."))
