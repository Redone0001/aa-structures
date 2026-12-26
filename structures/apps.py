"""Django app definition."""

from typing_extensions import override

from django.apps import AppConfig
from django.db.models.signals import pre_migrate


class StructuresConfig(AppConfig):
    """App config for Structures."""

    name = "structures"
    label = "structures"
    verbose_name = "Structures"

    @override
    def ready(self) -> None:
        from structures import checks

        pre_migrate.connect(checks.guard_owner_upgrade, sender=self)
