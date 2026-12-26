"""Preserve the Owner PK column and move the relationship to its own column.

Auth 6 only rewrites direct foreign keys to EVE models. If that rewrite
also changed the Owner PK, every FK to Owner would be left dangling.
"""

from django.db import migrations, models


def verify_owners(apps, schema_editor):
    alias = schema_editor.connection.alias
    owners = apps.get_model("structures", "Owner").objects.using(alias)
    corps = apps.get_model("eveonline", "EveCorporationInfo").objects.using(alias)
    if owners.exclude(pk__in=corps.values("pk")).exists():
        raise RuntimeError("Missing Auth corporation for a structure owner.")
    # Reject dangling links before an old orphan can accidentally match a new key.
    tables = [
        model._meta.db_table
        for model in apps.get_app_config("structures").get_models(
            include_auto_created=True
        )
        if model._meta.managed
    ]
    schema_editor.connection.check_constraints(table_names=tables)
    # Do this before schema changes even on databases without transactional DDL.
    if (
        corps.exclude(pk=models.F("corporation_id"))
        .filter(corporation_id__in=corps.values("pk"))
        .exists()
    ):
        raise RuntimeError(
            "Corporation EVE ID collides with an existing Auth PK. Resolve before migrating."
        )


def corporation_link():
    return models.OneToOneField(
        to="eveonline.evecorporationinfo",
        db_column="auth_corporation_id",
        related_name="structure_owner",
        help_text="Corporation owning structures",
        verbose_name="corporation",
        on_delete=models.CASCADE,
        null=True,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("structures", "0009_add_project_goal_notifications"),
        ("eveonline", "0025_remove_evecharacter_last_updated_and_more"),
    ]

    operations = [
        migrations.RunPython(verify_owners, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="owner",
            name="corporation",
            field=models.IntegerField(
                db_column="corporation_id",
                primary_key=True,
                editable=False,
                serialize=False,
            ),
        ),
        migrations.RenameField(
            model_name="owner",
            old_name="corporation",
            new_name="eve_corporation_id",
        ),
        migrations.AddField(
            model_name="owner",
            name="corporation",
            field=corporation_link(),
        ),
    ]
