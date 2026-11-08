# AA StratCom integration — 4.1.0+jaka1

This fork is based on the stable upstream tag **4.1.0** from
[AllianceAuth-Apps/aa-structures](https://github.com/AllianceAuth-Apps/aa-structures/releases/tag/4.1.0).
Upstream authorship, project links and the MIT license are retained. The authoritative
version is `structures.__version__`; Flit derives distribution metadata from it.
The fork's release tag is `4.1.0+jaka1`. Its [active tag ruleset](https://github.com/Redone0001/aa-structures/rules/26795545)
blocks updates and deletion, with no bypass actors. Tags are never force-pushed or reused.
There is no PyPI publishing job in this fork.

## Configuration

Keep `structures` and `aa_stratcom` in `INSTALLED_APPS`. The Python package and app
label for StratCom are both `aa_stratcom`; `structuretimers` is a separate optional
application. Install and migrate StratCom separately before selecting it here.

In Alliance Auth's `local.py`, set:

```python
STRUCTURES_ADD_TIMERS = True
STRUCTURES_COMMUNITY_TIMER_DESTINATION = "aa_stratcom"
```

`STRUCTURES_COMMUNITY_TIMER_DESTINATION` accepts exactly:

| Value | Community timers | Missing apps |
| --- | --- | --- |
| `"structuretimers"` (default) | Original `structuretimers.models.Timer` | Optional, as upstream; absence is skipped |
| `"aa_stratcom"` | `aa_stratcom.models.Timer` | Required; absence raises a configuration error |
| `"both"` | Both independent community apps | Both required; absence raises a configuration error |

The built-in `allianceauth.timerboard` destination continues to receive timers
whenever installed, regardless of the community selection. Installing StratCom
alone does not change the default selection. Unknown values, including lists or
`None`, raise `ImproperlyConfigured`; `manage.py check` reports `structures.E001`.
StratCom replica boards reject local timer writes; select a writable board.
All selected timer models must use the same database as the notification.

`STRUCTURES_TIMERS_ARE_CORP_RESTRICTED` still controls corporation visibility in
all destinations. `STRUCTURES_MOON_EXTRACTION_TIMERS_ENABLED` still controls moon
creation/cancellation. Existing feature switches, sovereignty alliance-main
eligibility and automatic notification age limits are unchanged.

## Mapping and cancellation

The same upstream generators serve every selected community model:

| Notification | Community timer type / time |
| --- | --- |
| Structure lost shield | Armor / notification timestamp + `timeLeft` |
| Structure lost armor | Hull / notification timestamp + `timeLeft` |
| Sovereignty structure reinforced | Final / `decloakTime`; alliance main only |
| Customs office reinforced | Final / `reinforceExitTime` |
| Skyhook lost shields | Final / payload `timestamp` |
| Generated POS reinforcement | Final / generated `reinforced_until` |
| Moon extraction started | Moon mining / `readyTime`, or null when absent as upstream |
| Moon extraction cancelled | Remove matching earlier extraction timers |

System, EVE type, UTC timestamps, friendly objective, corporation/alliance,
visibility, structure/owner names, planet/moon location and generated notes retain
upstream values. Known structure IDs are passed to StratCom for structure, POS
and extraction timers. Its normal save hooks run; the supplied fields are then
restored with its policy-aware queryset update because StratCom can otherwise
replace them from an existing recon Database record or owner standings. The
integration does not invent a user/character or change manual timer fields.

Moon cancellation now matches earlier notifications by **structure ID**, rather
than merely structure type. It deletes selected destinations' timers for matching
owner, location and extraction time. Community cancellation does not depend on
the *current* corporation-visibility setting, so changing that setting does not
strand an extraction timer. The upstream built-in timerboard's mapping is retained.

## Idempotency and retries

Upstream has one `is_timer_added` completion flag, not one flag per destination.
Its periodic manager selects only uncompleted eligible notifications within
`STRUCTURES_HOURS_UNTIL_STALE_NOTIFICATION` (24 hours by default), oldest first.
This fork does not reset flags, replay historical notifications or backfill timers.
Changing destination selection affects subsequent uncompleted notifications;
it does not copy already completed timers to the newly selected board.

Processing locks the concrete notification row (`Notification` or
`GeneratedNotification`) and rechecks the flag from the database. Timerboard and
all selected community writes, including cancellations and the completion flag,
share one database transaction. A destination exception rolls everything back,
propagates to the existing task error reporting, and leaves the flag false. The
normal periodic task can retry within the existing age window. After commit,
retries/stale callers return false without creating timers. There is no per-board
partial completion to reconcile. No destinations / disabled moon processing /
ineligible sovereignty notifications leave the flag unset as upstream.

Use a transactional production database with row locking, as Alliance Auth
normally does. SQLite tests verify rollback and sequential/stale retries; SQLite
does not provide `SELECT FOR UPDATE` concurrency semantics. External app signal
side effects (for example Celery messages emitted by the installed StratCom save
hooks) are outside the database transaction. Timer rows are atomic, but this fork
does not promise exactly-once Discord/Celery delivery. StratCom hooks currently
publish distance/notification jobs before transaction commit; production broker
and worker timing must be checked during installation.

## Install or upgrade an existing installation

These are operator commands, not commands executed against your running Auth by
this project. Back up the Auth database and current requirements/settings first.
Replace every angle-bracket placeholder with the actual deployment path/service.
Pause notification workers while changing the package and settings.

```bash
source "<ALLIANCE_AUTH_VENV>/bin/activate"
cd "<ALLIANCE_AUTH_PROJECT_DIR>"  # directory containing manage.py
sudo systemctl stop "<AA_CELERY_WORKER_SERVICE>" "<AA_CELERY_BEAT_SERVICE>"
python -m pip install --upgrade 'aa-structures @ git+https://github.com/Redone0001/aa-structures.git@4.1.0+jaka1'
```

Add the configuration above to your Auth `local.py`, keeping `aa_stratcom` in
`INSTALLED_APPS`. Replace the existing `aa-structures` requirement (do not retain
a second unpinned entry) with this persistent `requirements.txt` line:

```text
aa-structures @ git+https://github.com/Redone0001/aa-structures.git@4.1.0+jaka1
```

Then check the installed environment and the actual Django configuration:

```bash
python -m pip check
python manage.py check
python manage.py check --deploy
python manage.py migrate --check
python -c 'import structures; assert structures.__version__ == "4.1.0+jaka1"; print(structures.__version__)'
sudo systemctl restart "<AA_WEB_SERVICE>" "<AA_CELERY_WORKER_SERVICE>" "<AA_CELERY_BEAT_SERVICE>"
```

No migrations or static assets changed relative to upstream 4.1.0, so this upgrade
alone requires neither `migrate` nor `collectstatic`. If upgrading from an older
upstream release or installing StratCom for the first time, follow those releases'
migration/static requirements before restart. Resolve pending migrations and
material check failures before restarting; production deployment checks may also
report pre-existing site security warnings. Substitute Supervisor/container
commands if that is how your installation manages services.

Allow the normal notification-fetch and timer-processing schedule to process a
**new** eligible creation notification after restart. Do not reset flags or invoke
a historical replay. Note its notification ID in the logs; verify it using this
read-only shell session:

```bash
python manage.py shell
```

```python
from structures.models import Notification
from structures.core.notification_timers import _timer_details_notes
from aa_stratcom.models import Timer
n = Notification.objects.get(notification_id=NEW_NOTIFICATION_ID)  # replace placeholder
assert n.is_timer_added
rows = Timer.objects.filter(
    eve_corporation=n.owner.corporation,
    details_notes=_timer_details_notes(n),
)
assert rows.count() == 1
print(list(rows.values("id", "timer_type", "date", "structure_name", "visibility")))
```

Check the timer in StratCom as an appropriately authorized user and inspect worker
logs for distance/notification job failures. For a generated POS notification,
query `GeneratedNotification` by its new ID instead. Verify cancellation using a
new matching extraction cancellation, which should remove the extraction timer.

Keep the direct Git requirement during future Auth upgrades and deployment rebuilds.
Use `python -m pip install --upgrade -r requirements.txt`; do not replace this line
with `aa-structures`, `aa-structures>=...`, or an upstream branch/tag. Review a new
fork release explicitly before changing its pinned tag. A later upstream release
is not automatically included in this fork.

## Rollback to original upstream 4.1.0

Pause workers again, restore the earlier destination settings (remove
`STRUCTURES_COMMUNITY_TIMER_DESTINATION`), and replace the persistent requirement
with:

```text
aa-structures @ git+https://github.com/AllianceAuth-Apps/aa-structures.git@4.1.0
```

```bash
source "<ALLIANCE_AUTH_VENV>/bin/activate"
cd "<ALLIANCE_AUTH_PROJECT_DIR>"
sudo systemctl stop "<AA_CELERY_WORKER_SERVICE>" "<AA_CELERY_BEAT_SERVICE>"
python -m pip install --upgrade --force-reinstall --no-deps 'aa-structures @ git+https://github.com/AllianceAuth-Apps/aa-structures.git@4.1.0'
python -m pip check
python manage.py check
python -c 'import structures; assert structures.__version__ == "4.1.0"'
sudo systemctl restart "<AA_WEB_SERVICE>" "<AA_CELERY_WORKER_SERVICE>" "<AA_CELERY_BEAT_SERVICE>"
```

No reverse migration or static collection is required for this fork's changes.
Already created timers and completion flags remain; rollback does not delete or
replay them. Upstream resumes its original `structuretimers`/timerboard behavior.

## Release validation and reproducible integration tests

Local verification used Python 3.11.16, Alliance Auth 5.6.0, Django 5.2.19,
structuretimers 3.2.0, and the clean local StratCom source at commit
`b0605279fa2c8742faf449f4b7bee7091fcedc5d`. No AGENTS.md files were present in
these repositories or their applicable ancestor directories.

The relevant suite covers core generators, notification models, timer managers
and tasks: **225 tests passed**. The default configuration without community apps
also passed (20 discovered tests; 15 optional integration tests skipped). Pylint
on changed production modules scored 10/10; Black, isort, Flake8, Django checks,
`makemigrations structures --check --dry-run`, distribution builds and Twine
metadata validation passed.

Local tests used an isolated SQLite database, in-memory Django cache and fake
Redis, with app task-dispatch helpers mocked by the tests. Docker was unavailable
and MySQL development libraries were absent. Local `pip check` reports the missing
`mysqlclient` requirement of Alliance Auth; all other installed dependencies
satisfy their metadata. The Python/Django compatibility matrix, production
MariaDB row-lock concurrency, real broker/worker timing and external notification
delivery were not verified locally. No production installation was accessed.

The fork CI includes a separate `test-stratcom` job with real Redis and the pinned
StratCom commit, in addition to upstream's test jobs. To reproduce the integration
suite in a fresh development virtual environment with Redis available:

```bash
python -m pip install -e '.[test]' 'aa-structuretimers>=3' 'allianceauth>=5,<6' 'aa-stratcom @ git+https://github.com/Redone0001/aa-structuretimers.git@b0605279fa2c8742faf449f4b7bee7091fcedc5d'
DJANGO_SETTINGS_MODULE=testauth.settings_stratcom python runtests.py structures.tests.core structures.tests.models.test_notifications_1 structures.tests.models.test_notifications_2 structures.tests.models.test_notifications_3 structures.tests.test_managers_2 structures.tests.test_tasks --noinput -v 2
```
