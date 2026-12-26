"""Destination configuration and integration tests with a mocked StratCom destination."""

from unittest import skipUnless
from unittest.mock import Mock, patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from allianceauth.utils.testing import NoSocketsTestCase

from structures.checks import community_timer_destination_check
from structures.core import notification_timers
from structures.core.timer_destinations import community_timer_models
from structures.models import Notification
from structures.tests.testdata.factories import (
    GeneratedNotificationFactory,
    NotificationMoonMiningExtractionCanceledFactory,
    NotificationMoonMiningExtractionStartedFactory,
    NotificationStructureLostShieldFactory,
    RefineryFactory,
)

MODULE = "structures.core.notification_timers"
RESOLVER = "structures.core.timer_destinations"


class TestDestinationConfiguration(SimpleTestCase):
    def test_default_with_and_without_legacy_app(self):
        legacy = Mock()
        with override_settings(
            STRUCTURES_COMMUNITY_TIMER_DESTINATION="structuretimers"
        ):
            self.assertEqual(community_timer_models(legacy), (legacy,))
            self.assertEqual(community_timer_models(None), ())

    def test_stratcom_does_not_require_or_select_legacy(self):
        stratcom = Mock()
        with (
            override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="aa_stratcom"),
            patch(RESOLVER + ".apps.is_installed", return_value=True),
            patch(RESOLVER + ".apps.get_model", return_value=stratcom) as get,
        ):
            self.assertEqual(community_timer_models(None), (stratcom,))
            get.assert_called_once_with("aa_stratcom", "Timer")

    def test_both_resolves_distinct_apps(self):
        legacy, stratcom = Mock(), Mock()
        with (
            override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="both"),
            patch(RESOLVER + ".apps.is_installed", return_value=True),
            patch(RESOLVER + ".apps.get_model", return_value=stratcom),
        ):
            self.assertEqual(community_timer_models(legacy), (legacy, stratcom))

    def test_missing_opt_in_apps_fail_clearly(self):
        for destination, legacy in (
            ("aa_stratcom", None),
            ("both", None),
            ("both", Mock()),
        ):
            with (
                self.subTest(destination=destination, legacy=legacy),
                override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION=destination),
                patch(RESOLVER + ".apps.is_installed", return_value=False),
                self.assertRaisesMessage(ImproperlyConfigured, "requires"),
            ):
                community_timer_models(legacy)

    def test_invalid_values_are_not_silently_replaced(self):
        for value in ("stratcom", "", None, [], 123):
            with (
                self.subTest(value=value),
                override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION=value),
            ):
                with self.assertRaisesMessage(ImproperlyConfigured, "must be"):
                    community_timer_models(None)
                errors = community_timer_destination_check(None)
                self.assertEqual(errors[0].id, "structures.E001")


@patch(MODULE + ".StructureTimer", None)
class TestDestinationTransactions(NoSocketsTestCase):
    @patch(MODULE + ".AuthTimer", None)
    def test_absent_apps_do_not_fetch_tokens_or_mark_complete(self):
        notif = NotificationStructureLostShieldFactory(owner__characters=True)
        with patch.object(type(notif.owner), "fetch_token") as fetch:
            self.assertFalse(notification_timers.add_or_remove_timer(notif))
            fetch.assert_not_called()
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)

    @override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="aa_stratcom")
    def test_missing_opt_in_does_not_write_to_timerboard(self):
        notif = NotificationStructureLostShieldFactory(owner__characters=True)
        with self.assertRaises(ImproperlyConfigured):
            notification_timers.add_or_remove_timer(notif)
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)
        if notification_timers.AuthTimer:
            self.assertFalse(notification_timers.AuthTimer.objects.exists())

    @skipUnless(notification_timers.AuthTimer, "Requires Auth Timerboard")
    def test_rollback_retry_and_snapshot_for_opt_in_timer(self):
        notif = NotificationStructureLostShieldFactory(owner__characters=True)
        stale = Notification.objects.get(pk=notif.pk)
        model = Mock()
        model._meta.app_label = "aa_stratcom"
        model.objects.filter.return_value.update.side_effect = RuntimeError("snapshot")
        with patch(MODULE + ".community_timer_models", return_value=(model,)):
            with self.assertRaisesMessage(RuntimeError, "snapshot"):
                notification_timers.add_or_remove_timer(notif)
            notif.refresh_from_db()
            self.assertFalse(notif.is_timer_added)
            self.assertFalse(notification_timers.AuthTimer.objects.exists())
            model.objects.filter.return_value.update.side_effect = None
            self.assertTrue(notification_timers.add_or_remove_timer(notif))
            self.assertFalse(notification_timers.add_or_remove_timer(stale))
            self.assertTrue(stale.is_timer_added)
        timer = notification_timers.AuthTimer.objects.get()
        self.assertEqual(timer.eve_corp_id, notif.owner.corporation.pk)
        fields = model.objects.create.call_args.kwargs
        self.assertEqual(
            fields["structures_structure_id"], notif.parsed_text()["structureID"]
        )
        self.assertEqual(fields["eve_corporation"], notif.owner.corporation)
        self.assertEqual(fields["eve_alliance"], notif.owner.corporation.alliance)
        self.assertEqual(fields["objective"], model.Objective.FRIENDLY)
        self.assertEqual(fields["visibility"], model.Visibility.UNRESTRICTED)
        self.assertEqual(
            model.objects.filter.return_value.update.call_args.kwargs, fields
        )
        self.assertEqual(model.objects.create.call_count, 2)

    @skipUnless(notification_timers.AuthTimer, "Requires Auth Timerboard")
    def test_generated_notification_is_idempotent(self):
        notif = GeneratedNotificationFactory()
        self.assertTrue(notification_timers.add_or_remove_timer(notif))
        self.assertFalse(notification_timers.add_or_remove_timer(notif))
        self.assertEqual(notification_timers.AuthTimer.objects.count(), 1)

    @skipUnless(notification_timers.AuthTimer, "Requires Auth Timerboard")
    def test_moon_cancellation_keeps_unrelated_corporation_and_refinery(self):
        structure = RefineryFactory()
        other = RefineryFactory(owner=structure.owner, eve_type=structure.eve_type)
        started = NotificationMoonMiningExtractionStartedFactory(
            owner=structure.owner, structure=structure
        )
        notification_timers.add_or_remove_timer(started)
        timer = notification_timers.AuthTimer.objects.get()
        timer.pk = None
        timer.eve_corp = RefineryFactory().owner.corporation
        timer.save()
        wrong = NotificationMoonMiningExtractionCanceledFactory(
            owner=structure.owner, structure=other
        )
        self.assertFalse(notification_timers.add_or_remove_timer(wrong))
        cancelled = NotificationMoonMiningExtractionCanceledFactory(
            owner=structure.owner, structure=structure
        )
        self.assertTrue(notification_timers.add_or_remove_timer(cancelled))
        self.assertEqual(notification_timers.AuthTimer.objects.get().pk, timer.pk)
