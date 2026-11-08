"""Optional integration tests: install aa-stratcom, then use this settings module."""

from .settings_aa5.local import *  # noqa: F403,F401

INSTALLED_APPS += ["structuretimers", "aa_stratcom"]  # noqa: F405
