"""Rekey all owner references in one transaction, including automatic M2Ms."""

from django.db import migrations, models, transaction


def rekey(apps, schema_editor, target):
    connection = schema_editor.connection
    alias = connection.alias
    Owner = apps.get_model("structures", "Owner")
    owners = Owner.objects.using(alias)
    pairs = dict(owners.values_list("pk", target))
    if len(pairs) != owners.count() or len(set(pairs.values())) != len(pairs):
        raise RuntimeError("Missing or duplicate corporation for structure owner.")
    changes = {old: new for old, new in pairs.items() if old != new}
    if changes.keys() & changes.values():
        raise RuntimeError("Overlapping owner keys. Resolve before migrating.")
    if not changes:
        return

    # Include hidden through models (webhooks and ping groups), and any other
    # installed app with a concrete FK to this PK at this historical state.
    links = [
        (model, field.attname)
        for model in apps.get_models(include_auto_created=True)
        for field in model._meta.local_fields
        if field.is_relation
        and field.related_model is Owner
        and field.target_field.primary_key
    ]
    tables = [Owner._meta.db_table, *(model._meta.db_table for model, _ in links)]
    with transaction.atomic(using=alias):
        with connection.constraint_checks_disabled():
            for old, new in changes.items():
                for model, key in links:
                    model._base_manager.using(alias).filter(**{key: old}).update(
                        **{key: new}
                    )
                if owners.filter(pk=old).update(eve_corporation_id=new) != 1:
                    raise RuntimeError("Owner changed while migrating.")
        connection.check_constraints(table_names=tables)


def forwards(apps, schema_editor):
    owners = apps.get_model("structures", "Owner").objects.using(
        schema_editor.connection.alias
    )
    owners.update(corporation_id=models.F("pk"))
    rekey(apps, schema_editor, "corporation__corporation_id")


def backwards(apps, schema_editor):
    rekey(apps, schema_editor, "corporation_id")


class Migration(migrations.Migration):
    dependencies = [("structures", "0010_separate_owner_key")]
    operations = [migrations.RunPython(forwards, backwards, atomic=True)]
