"""Check the staged owner conversion without changing any records."""

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import DEFAULT_DB_ALIAS, connections

from structures.checks import verify_eve_ids


class Command(BaseCommand):
    """Check for overlapping Auth keys and invalid Structures references."""

    help = "Check EVE IDs and owner relationships after migrating Structures"

    def handle(self, *args, **options):
        """Exit with an error on ambiguous mappings or broken foreign keys."""
        verify_eve_ids(apps, DEFAULT_DB_ALIAS)
        tables = [
            model._meta.db_table
            for model in apps.get_app_config("structures").get_models(
                include_auto_created=True
            )
            if model._meta.managed
        ]
        connection = connections[DEFAULT_DB_ALIAS]
        connection.check_constraints(table_names=tables)
        self.stdout.write(
            self.style.SUCCESS("Structures owner and EVE ID checks passed.")
        )
