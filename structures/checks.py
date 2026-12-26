"""Django checks."""

import numbers

from django.conf import settings
from django.core import checks


@checks.register()
def structures_config_check(app_configs, **kwargs):  # noqa: ARG001
    """structures_config_check is a Django check that verifies that all periodic tasks
    have been configured correctly in settings.
    """
    if not hasattr(settings, "CELERYBEAT_SCHEDULE"):
        return []

    warnings = []
    for name, obj in settings.CELERYBEAT_SCHEDULE.items():
        _verify_task_config(
            warnings, name, obj, "structures.tasks.update_all_structures"
        )
        _verify_task_config(
            warnings, name, obj, "structures.tasks.fetch_all_notifications"
        )
    return warnings


def _verify_task_config(warnings: list, name: str, obj: dict, task_name: str):
    if obj["task"] != task_name:
        return

    schedule = obj["schedule"]
    if isinstance(schedule, numbers.Number):
        return

    warnings.append(
        checks.Warning(
            f'Periodic task has deprecated schedule: CELERYBEAT_SCHEDULE["{name}"]',
            hint=(
                'The value for "schedule" must be a positive number, '
                "not e.g. a cron definition. "
                f"Current value is: {schedule}"
            ),
            id="structures.W001",
        )
    )


@checks.register()
def structures_deprecated_settings_check(app_configs, **kwargs):  # noqa: ARG001
    """Warn about settings that are still set, but no longer have any effect."""
    if not hasattr(settings, "STRUCTURES_SHOW_JUMP_GATES"):
        return []

    return [
        checks.Warning(
            "STRUCTURES_SHOW_JUMP_GATES is deprecated and has no effect",
            hint="The jump gates tab is always shown. Please remove this setting.",
            id="structures.W002",
        )
    ]


@checks.register()
def community_timer_destination_check(app_configs, **kwargs):  # noqa: ARG001
    """Validate opt-in destinations before processing any notifications."""
    from django.apps import apps
    from django.core.exceptions import ImproperlyConfigured

    from structures.core.timer_destinations import community_timer_models

    try:
        legacy = (
            apps.get_model("structuretimers", "Timer")
            if apps.is_installed("structuretimers")
            else None
        )
        community_timer_models(legacy)
    except (ImproperlyConfigured, LookupError) as error:
        return [checks.Error(str(error), id="structures.E001")]
    return []


def verify_eve_ids(apps, using):
    """Stop on ambiguous EVE key mappings or missing/misassigned owners."""
    from django.core.management import CommandError
    from django.db.models import F

    for name, field in (
        ("EveCharacter", "character_id"),
        ("EveCorporationInfo", "corporation_id"),
        ("EveAllianceInfo", "alliance_id"),
        ("EveFactionInfo", "faction_id"),
    ):
        model = apps.get_model("eveonline", name)
        if model._meta.pk.name == field:
            continue
        rows = model.objects.using(using)
        overlap = rows.exclude(pk=F(field)).filter(
            **{f"{field}__in": rows.values("pk")}
        )
        if overlap.exists():
            raise CommandError(
                f"{name} has a conflicting EVE ID and database primary key."
            )
    owner = apps.get_model("structures", "Owner")
    owners = owner.objects.using(using)
    if owners.count() != owners.filter(pk=F("corporation__corporation_id")).count():
        raise CommandError("Structure owners do not match their EVE corporation IDs.")


def guard_owner_upgrade(sender, apps, plan, using, **kwargs):  # noqa: ARG001
    """Check the pre-migration models before Auth rewrites any corporation IDs."""
    from django.core.management import CommandError

    if not any(
        not backwards
        and migration.app_label == "eveonline"
        and migration.name == "0027_change_pk"
        for migration, backwards in plan
    ):
        return
    try:
        owner = apps.get_model("structures", "Owner")
    except LookupError:
        return  # Fresh installation, no existing owner table to convert.
    if (
        owner._meta.pk.name != "eve_corporation_id"
        or owner._meta.get_field("corporation").null
    ):
        raise CommandError(
            "Migrate Structures through 0012 on Auth 5 before upgrading to Auth 6."
        )
    verify_eve_ids(apps, using)
