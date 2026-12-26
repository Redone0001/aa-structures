"""Run checks, static collection and all Django tests from an installed wheel."""

import os
import sys
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def check(directory):
    import django
    from django.conf import settings
    from django.contrib.staticfiles.storage import staticfiles_storage
    from django.core.management import call_command
    from django.template.loader import get_template

    import structures

    package = Path(structures.__file__).parent
    assert sys.flags.isolated and package.is_relative_to(sys.prefix), package
    assert find_spec("aa_stratcom") is None
    if os.environ.get("TEST_STRUCTURETIMERS") != "1":
        assert find_spec("app_utils") is None
        assert find_spec("structuretimers") is None
    print(
        f"Testing {package} {version('aa-structures')} with AA {version('allianceauth')}, "
        f"Django {django.get_version()}, ESI {version('django-esi')}, "
        f"Eve Universe {version('django-eveuniverse')}, SDE {version('django-eveonline-sde')}",
        flush=True,
    )
    os.environ["DJANGO_SETTINGS_MODULE"] = "testauth.settings_aa5.local"
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    os.chdir(directory)
    settings.STATIC_ROOT = directory / "static"
    settings.STORAGES["staticfiles"]["BACKEND"] = (
        "allianceauth.framework.staticfiles.storage.AaManifestStaticFilesStorage"
    )
    without_timers = "--without-timers" in sys.argv
    if without_timers:
        settings.INSTALLED_APPS.remove("allianceauth.timerboard")
    django.setup()
    call_command("check")
    call_command("makemigrations", "structures", check_changes=True, dry_run=True)
    call_command("migrate", interactive=False, verbosity=0)
    call_command("structures_check_ids")
    if without_timers:
        from structures.core import notification_timers
        from structures.tests.testdata.factories import (
            NotificationStructureLostShieldFactory,
        )

        assert notification_timers.AuthTimer is None
        assert notification_timers.StructureTimer is None
        notification = NotificationStructureLostShieldFactory()
        assert not notification.add_or_remove_timer()
        notification.refresh_from_db()
        assert not notification.is_timer_added
        print("Fresh installation without any timer apps passed.")
        return
    call_command("collectstatic", interactive=False, verbosity=0)
    assets = list((package / "static" / "structures").rglob("*.*"))
    for asset in assets:
        name = str(asset.relative_to(package / "static"))
        assert (
            settings.STATIC_ROOT / staticfiles_storage.stored_name(name)
        ).is_file(), name
    templates = list((package / "templates").rglob("*.html"))
    for template in templates:
        get_template(str(template.relative_to(package / "templates")))
    assert assets and templates
    print(
        f"Verified {len(assets)} static assets and {len(templates)} templates.",
        flush=True,
    )
    call_command("test", "structures", interactive=False)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / ".temp"
    root.mkdir(exist_ok=True)
    with (
        TemporaryDirectory(dir=root) as temp,
        patch(
            "socket.socket.connect",
            side_effect=AssertionError("Unexpected network access"),
        ),
    ):
        check(Path(temp))
