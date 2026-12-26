"""Enforce the populated Auth link in a separate schema transaction."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("structures", "0011_owner_eve_ids")]

    operations = [
        migrations.AlterField(
            model_name="owner",
            name="corporation",
            field=models.OneToOneField(
                to="eveonline.evecorporationinfo",
                db_column="auth_corporation_id",
                related_name="structure_owner",
                help_text="Corporation owning structures",
                verbose_name="corporation",
                on_delete=models.CASCADE,
            ),
        ),
    ]
