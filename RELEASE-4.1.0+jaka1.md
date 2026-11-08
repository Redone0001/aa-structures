# aa-structures 4.1.0+jaka1

Based on upstream stable release 4.1.0, commit
`1f34095544f5ea7f6cd6af2922a25a59eb33b9ab`. Upstream attribution and MIT licensing
are retained. This is a Git-installable fork release; nothing is published to PyPI.

- Add `STRUCTURES_COMMUNITY_TIMER_DESTINATION`: `structuretimers` (default),
  `aa_stratcom`, or `both`. Preserve the built-in Alliance Auth timerboard.
- Support every upstream timer-producing notification, including generated POS,
  skyhooks and moon extraction creation/cancellation, with the actual StratCom model.
- Preserve supplied fields through StratCom save hooks and link known structure IDs.
- Validate opt-in dependencies with Django checks. Reject unsupported settings.
- Lock notification rows and commit all destinations and `is_timer_added` together;
  roll back partial failures and prevent duplicate rows on retry. No historical replay.
- Match moon cancellation by structure ID and allow community cancellation after a
  visibility-setting change.
- Add focused integration tests and a CI job using pinned StratCom source.

Validation: 225 relevant tests passed locally against the actual StratCom source
at `b0605279fa2c8742faf449f4b7bee7091fcedc5d`; default optional-app checks passed;
changed-module lint/format checks, Django schema-drift check, wheel/sdist builds
and Twine checks passed. SQLite/fake Redis were used locally. MariaDB concurrency,
real Celery/Discord delivery and the full compatibility matrix remain unverified.
Local pip check reports only the unavailable MySQL driver. No running Auth was modified.

No new migrations or static assets. See
[installation, persistent requirements pin, verification and rollback](docs/stratcom.md).
Completed notifications are not copied when changing destinations. StratCom's
external task-dispatch side effects are outside the database transaction.

The version tag is protected against updates and deletion by an active GitHub
[tag ruleset](https://github.com/Redone0001/aa-structures/rules/26795545) with no bypass actors.
