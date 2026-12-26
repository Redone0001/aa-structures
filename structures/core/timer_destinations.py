"""Resolve optional community timer destinations without importing absent apps."""

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

SETTING = "STRUCTURES_COMMUNITY_TIMER_DESTINATION"


def community_timer_models(legacy_model):
    """The default keeps legacy optional-app behavior; opt-in targets are required."""
    destination = getattr(settings, SETTING, "structuretimers")
    if destination not in ("structuretimers", "aa_stratcom", "both"):
        raise ImproperlyConfigured(
            f"{SETTING} must be 'structuretimers', 'aa_stratcom', or 'both'; "
            f"got {destination!r}."
        )
    models = []
    if destination in ("structuretimers", "both"):
        if legacy_model is not None:
            models.append(legacy_model)
        elif destination == "both":
            raise ImproperlyConfigured(f"{SETTING}='both' requires structuretimers.")
    if destination in ("aa_stratcom", "both"):
        if not apps.is_installed("aa_stratcom"):
            raise ImproperlyConfigured(
                f"{SETTING}={destination!r} requires aa_stratcom."
            )
        models.append(apps.get_model("aa_stratcom", "Timer"))
    return tuple(models)
