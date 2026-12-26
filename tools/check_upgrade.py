"""Exercise installed wheels across a real SQLite upgrade in isolated interpreters.

Run with four Python paths in order: old 4.1 on AA 5.6, then the candidate
on AA 5.6, AA 5.7.1 and AA 6.0.0a2. No live project settings are loaded.
"""

import os
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = "4.3.0a1+jaka1"
CORP = 98_234_567
ALLIANCE = 99_345_678
CHAR = 91_234_567
STRUCTURE = 1_000_123_456_789


def seed():
    """Create distinct keys, two allied owners and an unrelated owner."""
    from django.contrib.auth.models import Group
    from django.utils.timezone import now

    from allianceauth.timerboard.models import Timer

    from structures.tests.testdata.factories import (
        EveAllianceInfoFactory,
        EveCharacterFactory,
        EveCorporationInfoFactory,
        GeneratedNotificationFactory,
        NotificationStructureLostShieldFactory,
        OwnerFactory,
        StructureFactory,
        StructureTagFactory,
        UserMainDefaultOwnerFactory,
        WebhookFactory,
    )

    alliance = EveAllianceInfoFactory(id=41, alliance_id=ALLIANCE)
    corp = EveCorporationInfoFactory(id=53, corporation_id=CORP, alliance=alliance)
    main = EveCharacterFactory(id=67, character_id=CHAR, corporation=corp)
    user = UserMainDefaultOwnerFactory(username="pilot", main_character__character=main)
    ownership = main.character_ownership
    group = Group.objects.create(name="Ping")
    hook = WebhookFactory(name="Owner hook")
    owner = OwnerFactory(
        corporation=corp,
        characters=[main],
        character_ownership=ownership,
        webhooks=[hook],
        is_alliance_main=True,
    )
    owner.ping_groups.add(group)
    hook.ping_groups.add(group)
    owner.characters.update(error_count=2)
    structure = StructureFactory(id=STRUCTURE, owner=owner, name="Keep this structure")
    structure.tags.set([StructureTagFactory(name="Original tag")])
    notification = NotificationStructureLostShieldFactory(
        owner=owner,
        structure=structure,
        notification_id=1234,
        is_sent=True,
        is_timer_added=True,
    )
    notification.structures.add(structure)
    GeneratedNotificationFactory(
        owner=owner,
        structures=[structure],
        details={"original": True},
        is_sent=False,
        is_timer_added=True,
    )
    Timer.objects.create(
        eve_corp=corp, eve_character=main, user=user, eve_time=now(), system="Amamake"
    )
    for number, ally in [(1, alliance), (2, None)]:
        other = EveCorporationInfoFactory(
            id=53 + number,
            corporation_id=CORP + number,
            alliance=ally,
            create_alliance=False,
        )
        other_owner = OwnerFactory(corporation=other, characters=False, webhooks=False)
        other_structure = StructureFactory(id=STRUCTURE + number, owner=other_owner)
        # Notification IDs are only unique within an owner.
        NotificationStructureLostShieldFactory(
            owner=other_owner,
            structure=other_structure,
            notification_id=1234,
        )


def verify(stage):
    """Check joins, raw keys, permissions and worker lookups after each step."""
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Permission
    from django.db import connection
    from django.db.migrations.recorder import MigrationRecorder

    from allianceauth.eveonline.models import (
        EveAllianceInfo,
        EveCharacter,
        EveCorporationInfo,
    )
    from allianceauth.timerboard.models import Timer

    from structures import tasks
    from structures.models import (
        GeneratedNotification,
        Notification,
        Owner,
        OwnerCharacter,
        Structure,
    )

    connection.check_constraints()
    applied = MigrationRecorder(connection).applied_migrations()
    assert ("structures", "0009_add_project_goal_notifications") in applied
    assert ("authentication", "0025_v5squash") in applied
    assert ("eveonline", "0019_v5squash") in applied
    assert (("structures", "0012_require_owner_corporation") in applied) == (
        stage != "old"
    )
    is_v6 = stage == "6"
    assert (("eveonline", "0028_remove_old_id_fields") in applied) == is_v6
    corp_pk, alliance_pk, char_pk = (CORP, ALLIANCE, CHAR) if is_v6 else (53, 41, 67)
    owner_pk = 53 if stage == "old" else CORP
    corp = EveCorporationInfo.objects.get(pk=corp_pk)
    alliance = EveAllianceInfo.objects.get(pk=alliance_pk)
    char = EveCharacter.objects.get(pk=char_pk)
    assert corp.corporation_id == CORP and corp.alliance == alliance
    assert alliance.alliance_id == ALLIANCE
    assert (
        char.character_id == CHAR
        and char.corporation_id == CORP
        and char.alliance_id == ALLIANCE
    )
    user = get_user_model().objects.get(username="pilot")
    assert user.profile.main_character_id == char_pk
    assert user.has_perm("structures.basic_access") and user.has_perm(
        "structures.add_structure_owner"
    )
    assert (
        Owner.objects.count()
        == Structure.objects.count()
        == Notification.objects.count()
        == 3
    )
    assert OwnerCharacter.objects.count() == GeneratedNotification.objects.count() == 1
    owner = Owner.objects.get(pk=owner_pk)
    assert (
        owner.corporation_id == corp_pk
        and owner.corporation == corp
        and owner.is_alliance_main
    )
    assert owner.webhooks.get().name == "Owner hook"
    assert owner.ping_groups.get().name == "Ping"
    assert owner.webhooks.get().ping_groups.get() == owner.ping_groups.get()
    link = owner.characters.get()
    assert (
        link.character_ownership
        == owner.character_ownership
        == char.character_ownership
    )
    assert link.character_ownership.user == user and link.character_id() == CHAR
    assert (
        link.error_count == 2
        and link.is_enabled
        and link.valid_token().character_id == CHAR
    )
    for i in range(3):
        item = Structure.objects.get(pk=STRUCTURE + i)
        assert (
            item.owner_id == owner_pk + i
            and item.owner.corporation.corporation_id == CORP + i
        )
        assert item.owner.notification_set.get().notification_id == 1234
    structure = owner.structures.get()
    assert (
        structure.name == "Keep this structure"
        and structure.tags.get().name == "Original tag"
    )
    notification = owner.notification_set.get()
    assert (
        notification.structures.get() == structure
        and notification.is_timer_added
        and notification.is_sent
    )
    generated = GeneratedNotification.objects.get(owner=owner)
    assert generated.structures.get() == structure and generated.details == {
        "original": True
    }
    assert generated.is_timer_added and not generated.is_sent
    timer = Timer.objects.get()
    assert (
        timer.eve_corp_id == corp_pk
        and timer.eve_character_id == char_pk
        and timer.user == user
    )
    assert set(
        Structure.objects.visible_for_user(user).values_list("pk", flat=True)
    ) == {STRUCTURE}
    if stage != "old":
        with patch.object(Owner, "fetch_notifications_esi", autospec=True) as fetch:
            tasks.fetch_notification_for_owner(owner_pk=CORP)
            assert fetch.call_args.args[0] == owner
        assert not notification.add_or_remove_timer() and Timer.objects.count() == 1
    if is_v6:
        assert not EveCorporationInfo.objects.filter(pk=53).exists()
        user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="structures",
                codename="view_alliance_structures",
            )
        )
        user = get_user_model().objects.get(pk=user.pk)
        assert set(
            Structure.objects.visible_for_user(user).values_list("pk", flat=True)
        ) == {STRUCTURE, STRUCTURE + 1}
    print(
        f"{stage}: verified owner={owner_pk}, corp={corp.pk}, character={char.pk}, alliance={alliance.pk}",
        flush=True,
    )


def check_collision():
    """An intersecting key must stop the upgrade without changing any owner."""
    from django.core.management import call_command
    from django.db import connection
    from django.db.migrations.recorder import MigrationRecorder

    from allianceauth.eveonline.models import EveCorporationInfo

    from structures.models import Structure

    EveCorporationInfo.objects.create(
        id=CORP,
        corporation_id=CORP + 10,
        corporation_name="Collision",
        corporation_ticker="X",
        member_count=1,
    )
    try:
        call_command("migrate", interactive=False, verbosity=0)
    except RuntimeError as error:
        assert "collides" in str(error)
    else:
        raise AssertionError("Overlapping corporation ID was accepted")
    assert ("structures", "0010_separate_owner_key") not in MigrationRecorder(
        connection
    ).applied_migrations()
    assert Structure.objects.get(pk=STRUCTURE).owner_id == 53
    connection.check_constraints()
    print("Collision rejected before changing the owner table", flush=True)


def stage_test(stage):
    import django
    from django.conf import settings
    from django.core.management import call_command

    import structures

    assert sys.flags.isolated and Path(structures.__file__).is_relative_to(sys.prefix)
    assert version("aa-structures") == ("4.1.0" if stage == "old" else CANDIDATE)
    assert version("allianceauth") == {
        "6": "6.0.0a2",
        "early": "6.0.0a2",
        "57": "5.7.1",
    }.get(stage, "5.6.0")
    # Add only the test project after loading the wheel from site-packages.
    sys.path.append(str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "testauth.settings_aa5.local"
    os.environ.pop("TEST_STRUCTURETIMERS", None)
    os.environ.pop("AA_V6_SKIP_INTEGRITY_CHECKS", None)
    os.environ.pop("AA_V6_CONFIRM_MIGRATION", None)
    db = Path.cwd() / ("conflict.sqlite3" if stage == "conflict" else "upgrade.sqlite3")
    assert (db.parent / "isolated-test").exists()
    settings.DATABASES["default"]["NAME"] = str(db)
    django.setup()
    if stage == "early":
        from django.core.management import CommandError
        from django.db import connection
        from django.db.migrations.recorder import MigrationRecorder

        try:
            call_command("migrate", interactive=False, verbosity=0)
        except CommandError as error:
            assert "0012 on Auth 5" in str(error)
        else:
            raise AssertionError("Skipped preparation on Auth 5")
        assert ("eveonline", "0027_change_pk") not in MigrationRecorder(
            connection
        ).applied_migrations()
        connection.check_constraints()
        print("Premature Auth 6 migration blocked", flush=True)
        return
    if stage == "conflict":
        check_collision()
        return
    if stage == "6":
        # The parent took a copy of this disposable DB. Run Auth's real checks.
        os.environ["AA_V6_CONFIRM_MIGRATION"] = "1"
    call_command("migrate", interactive=False, verbosity=1)
    if stage == "old":
        seed()
    else:
        call_command("structures_check_ids")
    verify(stage)
    if stage == "57":
        call_command("aa_v6_db_integrity_checks")


def run(old, aa56, aa57, aa6):
    with TemporaryDirectory(dir=ROOT / ".temp") as temp:
        path = Path(temp)
        (path / "isolated-test").touch()

        def run_stage(interpreter, stage):
            subprocess.run(
                [str(Path(interpreter).absolute()), "-I", __file__, stage],
                cwd=path,
                check=True,
            )

        run_stage(old, "old")
        shutil.copyfile(path / "upgrade.sqlite3", path / "conflict.sqlite3")
        run_stage(aa56, "conflict")
        run_stage(aa6, "early")
        run_stage(aa56, "56")
        run_stage(aa57, "57")
        shutil.copyfile(path / "upgrade.sqlite3", path / "backup.sqlite3")
        run_stage(aa6, "6")


if __name__ == "__main__":
    if len(sys.argv) == 5:
        (ROOT / ".temp").mkdir(exist_ok=True)
        run(*sys.argv[1:])
    elif sys.flags.isolated and len(sys.argv) == 2:
        with patch(
            "socket.socket.connect",
            side_effect=AssertionError("Unexpected network access"),
        ):
            stage_test(sys.argv[1])
    else:
        raise SystemExit("Pass Python executables for old, 5.6.0, 5.7.1 and 6.0.0a2.")
