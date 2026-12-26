# Staging Structures for Auth 5 and 6

Version `4.3.0a1+jaka1` is a fork prerelease based on upstream 4.2.1. It incorporates the optional timer routing from `4.1.0+jaka1`. Limit use to an isolated staging copy with outbound ESI, mail and webhook delivery disabled or redirected to test doubles. Use a separate database, cache and broker. No live service or production database was tested.

## Package selection

Use Python 3.13 and a fresh virtual environment for each stage. The files below contain the tested direct pins. They are relative to the fork checkout. Each row also uses `django-esi==10.2.0` and `django-eveonline-sde==2.0.0`. Keep SDE if the site uses it. Structures gets its universe data from Eve Universe.

| Requirements | Alliance Auth | Django | django-eveuniverse |
| --- | --- | --- | --- |
| `requirements/aa560.txt` | 5.6.0 | 5.2.20 | 2.2.0 |
| `requirements/aa571.txt` | 5.7.1 | 5.2.20 | 2.3.0 |
| `requirements/aa600.txt` | 6.0.0a2 | 6.1.4 | 2.3.0 |

Pin Auth explicitly. The integration allows Auth from 5.6.0 through 6.0.0a2. Later alphas and stable Auth 6 need separate validation. The 5.6 requirements reproduce the older Eve Universe combination. Sites already on 2.3.0 can use that version on 5.6 instead of downgrading. Keep a complete record of the site's other applications and their compatible versions.

Build once from the reviewed integration commit. From a clean checkout in a build environment, run the following commands. Set `FORK` to the checkout location in each staging shell.

```bash
export FORK="$PWD"
git rev-parse HEAD
python -m pip install build
python -m build --wheel --outdir .temp/staging
```

Install that wheel in each stage's environment. Set `STAGE` to `aa560`, then `aa571`, then `aa600` in the order below. Use the same wheel at every step. Explicitly pinning the alpha avoids enabling prereleases across the whole dependency set.

```bash
python -m pip install -r "$FORK/requirements/$STAGE.txt" \
    "$FORK/.temp/staging/aa_structures-4.3.0a1+jaka1-py3-none-any.whl"
python -m pip check
```

Resolve other installed apps against the same pins before proceeding. Auth 6 uses `django-celery-beat-next==2.10` in place of `django-celery-beat`, as well as a different django-sri major version. Do not mix the two beat distributions in one environment. Structures has no App Utils dependency. App Utils 1.35.0 and published Structure Timers 3.3.0 require Auth below 6. If any installed application still requires them, stop at Auth 5 until its migration path is resolved. Removing an app from settings alone can leave foreign keys and applied migrations behind. Never bypass Auth's integrity checks.

## Existing 4.1.0 database

1. Rehearse on a restored backup. Stop writers and periodic scheduling, drain old Structures jobs and stop workers before changing owner keys. Capture row counts and a sample of corporation, pilot, structure, notification, webhook and group links. Verify a restore before proceeding.
2. Keep Auth at **5.6.0**. Finish pending migrations on the existing installation. Install the fork using `aa560`, retaining `eveuniverse` and `structures` in `INSTALLED_APPS`. Preserve existing SDE configuration, including `modeltranslation` first and `eve_sde` when in use. Run the checks below from the Auth project. Confirm `structures.0012_require_owner_corporation` is applied before switching Auth.
3. Switch to **5.7.1** using `aa571`. Use the matching Auth project settings and run the same checks. Run `python manage.py aa_v6_db_integrity_checks` and inspect the output for errors, including uninstalled apps. Any conflict or missing relation requires resolution on the Auth 5 copy. Back up this verified state again.
4. Switch to **6.0.0a2** using `aa600` with the same database and all required compatible applications enabled. Use the matching Auth settings. Run the checks again. Confirm the backup when Auth prompts. Its own `eveonline.0026` through `0028` must run normally. Do not fake migrations, remove history or skip integrity checks.
5. Compare the saved counts and links. Verify an owner's corporation, sync character, token permissions, tags, notification flags, webhooks and ping groups. Verify corporation and alliance visibility with separate accounts. Check the three pages and notification assets after static collection. Only start matching staging workers once the checks pass.

```bash
python manage.py check
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations structures authentication eveonline
python manage.py structures_check_ids
python manage.py collectstatic --noinput
```

A fresh site can use the desired row directly. Follow [application configuration and ESI scopes](operations.md#step-2-update-eve-online-app) and run the same migration and static checks. Keep the existing periodic tasks `structures.tasks.update_all_structures` and `structures.tasks.fetch_all_notifications` with numeric intervals. The upstream defaults are 1800 and 300 seconds respectively.

### What changes in the database

The old migrations depend on the shared `authentication.0025_v5squash` and `eveonline.0019_v5squash` nodes. Their operation lists and applied history stay intact. In 4.1 the owner primary key was also the Auth corporation FK. Auth's conversion updates direct EVE references and cannot propagate that key to the owner's children.

Structures 0010 separates the Auth relationship into `auth_corporation_id`. Migration 0011 copies the link and moves the original owner PK column and incoming owner references to the real EVE corporation ID in one data transaction. It includes structures, owner characters, both kinds of notifications and the webhook and ping group join tables. Migration 0012 makes the Auth link mandatory. In the ORM, `owner.pk` and `structure.owner_id` are now EVE IDs even on Auth 5. `owner.corporation_id` remains the linked Auth PK until Auth 6 converts it. Custom tasks must pass `owner.pk`. Old queued IDs and bookmarked owner admin URLs can be stale.

If any step fails, keep writers stopped. Restore the matching database backup, application environments, settings and static files as a set. Auth 6 changes keys across applications in multiple transactions. Rolling back just the wheel cannot recover the old keys.

## Timer destinations

No timer app is required. Leave `STRUCTURES_COMMUNITY_TIMER_DESTINATION` unset for the existing default. Auth's built-in `allianceauth.timerboard` remains an independent destination whenever installed and timers are enabled. These options control only community destinations.

| Setting value | Community destination |
| --- | --- |
| `"structuretimers"` (default) | Write to Structure Timers if installed. Otherwise skip it. |
| `"aa_stratcom"` | Require an already configured, compatible StratCom Timer model. |
| `"both"` | Require both community apps. |

Leave StratCom absent on sites that do not use it. The opt-in calls were tested with a mock, with no live StratCom, replica or outbox validation. Structure Timers 3.3.0 was tested on Auth 5.7.1 only. Use `STRUCTURES_ADD_TIMERS = False` to disable all timer writes. `STRUCTURES_MOON_EXTRACTION_TIMERS_ENABLED` and `STRUCTURES_TIMERS_ARE_CORP_RESTRICTED` retain their existing meanings.

All participating tables must share a transactional database. A destination failure rolls back timer writes and the completion flag. Changing the setting does not replay completed notifications. External side effects triggered by another app are outside that database transaction.

## Reproducing the checks

On a Unix development host with Python 3.13, Node 24, mysqlclient build prerequisites and tox 4, run `tox run -e py313-aa560,py313-aa571,py313-aa600,upgrade,docs,js`. The first three environments test installed wheels. The upgrade environment starts with the published 4.1.0 wheel and invokes all three interpreters against a temporary SQLite database. It also checks conflicting IDs and an attempted premature upgrade. The suite uses in-process Redis and mocked outbound calls. Repeat the migration on a copy of the target database engine before any deployment, especially to validate DDL, FK handling, row locking and queue behavior.
