"""EVE IDs remain distinct from Auth 5 surrogate keys."""

from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase

from structures import tasks
from structures.models import Owner, Structure
from structures.tests.testdata.factories import (
    EveCorporationInfoFactory,
    OwnerFactory,
    StructureFactory,
)


class TestOwnerKeys(TestCase):
    def test_worker_and_foreign_key_use_the_eve_id(self):
        corp = EveCorporationInfoFactory(corporation_id=98_321_456)
        owner = OwnerFactory(corporation=corp, characters=True)
        structure = StructureFactory(owner=owner)
        self.assertEqual(owner.pk, corp.corporation_id)
        self.assertEqual(owner.corporation_id, corp.pk)
        self.assertEqual(owner.characters.get().owner_id, corp.corporation_id)
        self.assertEqual(structure.owner_id, corp.corporation_id)
        self.assertEqual(
            owner.fetch_token().character_id, owner.characters.get().character_id()
        )
        with patch.object(Owner, "update_structures_esi", autospec=True) as update:
            tasks.update_structures_esi_for_owner(corp.corporation_id)
            self.assertEqual(update.call_args.args[0], owner)
            if corp.pk != corp.corporation_id:
                with self.assertRaises(Owner.DoesNotExist):
                    tasks.update_structures_esi_for_owner(corp.pk)
        self.assertEqual(Structure.objects.get().owner.corporation, corp)

    def test_wrong_explicit_key_does_not_overwrite_an_owner(self):
        owner = OwnerFactory()
        other = EveCorporationInfoFactory()
        with self.assertRaises(ValueError):
            Owner(pk=owner.pk, corporation=other).save()
        self.assertEqual(Owner.objects.get().corporation, owner.corporation)

    def test_reassignment_refused_before_saving(self):
        owner = OwnerFactory()
        original = owner.corporation
        owner.corporation = EveCorporationInfoFactory()
        with self.assertRaises(ValueError):
            owner.save()
        self.assertEqual(Owner.objects.get().corporation, original)

    def test_check_detects_mismatched_corporation(self):
        owner = OwnerFactory()
        other = EveCorporationInfoFactory()
        Owner.objects.filter(pk=owner.pk).update(corporation=other)
        with self.assertRaisesMessage(CommandError, "do not match"):
            call_command("structures_check_ids")
