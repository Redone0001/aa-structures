"""Destination configuration and integration tests using real optional models."""

from unittest import skipUnless
from unittest.mock import Mock, patch

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from app_utils.testing import NoSocketsTestCase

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
        with override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="aa_stratcom"):
            with patch(RESOLVER + ".apps.is_installed", return_value=True):
                with patch(RESOLVER + ".apps.get_model", return_value=stratcom) as get:
                    self.assertEqual(community_timer_models(None), (stratcom,))
                    get.assert_called_once_with("aa_stratcom", "Timer")

    def test_both_resolves_distinct_apps(self):
        legacy, stratcom = Mock(), Mock()
        with override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="both"):
            with patch(RESOLVER + ".apps.is_installed", return_value=True):
                with patch(RESOLVER + ".apps.get_model", return_value=stratcom):
                    self.assertEqual(community_timer_models(legacy), (legacy, stratcom))

    def test_missing_opt_in_apps_fail_clearly(self):
        for destination, legacy in (
            ("aa_stratcom", None),
            ("both", None),
            ("both", Mock()),
        ):
            with self.subTest(destination=destination, legacy=legacy):
                with override_settings(
                    STRUCTURES_COMMUNITY_TIMER_DESTINATION=destination
                ):
                    with patch(RESOLVER + ".apps.is_installed", return_value=False):
                        with self.assertRaisesMessage(ImproperlyConfigured, "requires"):
                            community_timer_models(legacy)

    def test_invalid_values_are_not_silently_replaced(self):
        for value in ("stratcom", "", None, [], 123):
            with self.subTest(value=value):
                with override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION=value):
                    with self.assertRaisesMessage(ImproperlyConfigured, "must be"):
                        community_timer_models(None)
                    errors = community_timer_destination_check(None)
                    self.assertEqual(errors[0].id, "structures.E001")


if apps.is_installed("aa_stratcom") and apps.is_installed("structuretimers"):
    from aa_stratcom.models import Timer as StratComTimer
    from structuretimers.models import Timer as LegacyTimer

    from structures.tests.core import test_notification_structuretimers as legacy_tests

    @override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="aa_stratcom")
    class TestStratComMappings(legacy_tests.TestTimersForStructureTimers):
        """Run upstream mappings against the real renamed optional app."""

        def setUp(self):
            for patcher in (
                patch.object(legacy_tests, "Timer", StratComTimer),
                patch(
                    "aa_stratcom.models._task_calc_timer_distances_for_all_staging_systems",
                    Mock(),
                ),
                patch("aa_stratcom.models._task_calc_structure_distances", Mock()),
                patch("aa_stratcom.models.AA_STRATCOM_NOTIFICATIONS_ENABLED", False),
            ):
                patcher.start()
                self.addCleanup(patcher.stop)


@skipUnless(
    apps.is_installed("aa_stratcom") and apps.is_installed("structuretimers"),
    "Requires both optional community apps (testauth.settings_stratcom)",
)
@override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="both")
@patch(
    "structuretimers.models._task_calc_timer_distances_for_all_staging_systems", Mock()
)
@patch("structuretimers.models.STRUCTURETIMERS_NOTIFICATIONS_ENABLED", False)
class TestDestinationTransactions(NoSocketsTestCase):
    def setUp(self):
        self.patches = [
            patch("aa_stratcom.models._task_calc_structure_distances", Mock()),
            patch(
                "aa_stratcom.models._task_calc_timer_distances_for_all_staging_systems",
                Mock(),
            ),
            patch("aa_stratcom.models.AA_STRATCOM_NOTIFICATIONS_ENABLED", False),
        ]
        for patcher in self.patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def assert_counts(self, expected):
        self.assertEqual(LegacyTimer.objects.count(), expected)
        self.assertEqual(StratComTimer.objects.count(), expected)
        if notification_timers.AuthTimer:
            self.assertEqual(notification_timers.AuthTimer.objects.count(), expected)

    def test_duplicate_stale_instance_and_destination_change_do_not_replay(self):
        notif = NotificationStructureLostShieldFactory()
        stale = Notification.objects.get(pk=notif.pk)
        self.assertTrue(notification_timers.add_or_remove_timer(notif))
        self.assertFalse(notification_timers.add_or_remove_timer(stale))
        self.assertTrue(stale.is_timer_added)
        with override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="aa_stratcom"):
            self.assertFalse(notification_timers.add_or_remove_timer(notif))
        self.assert_counts(1)

    def test_partial_failure_rolls_back_all_destinations_and_retry_succeeds(self):
        notif = NotificationStructureLostShieldFactory()
        with patch.object(
            StratComTimer.objects, "create", side_effect=RuntimeError("failed")
        ):
            with self.assertRaisesMessage(RuntimeError, "failed"):
                notification_timers.add_or_remove_timer(notif)
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)
        self.assert_counts(0)
        self.assertTrue(notification_timers.add_or_remove_timer(notif))
        self.assert_counts(1)
        self.assertFalse(notification_timers.add_or_remove_timer(notif))
        self.assert_counts(1)

    def test_failure_after_stratcom_save_rolls_back_stratcom_too(self):
        notif = NotificationStructureLostShieldFactory()
        with patch.object(
            StratComTimer.objects, "filter", side_effect=RuntimeError("snapshot")
        ):
            with self.assertRaisesMessage(RuntimeError, "snapshot"):
                notification_timers.add_or_remove_timer(notif)
        self.assert_counts(0)
        self.assertTrue(notification_timers.add_or_remove_timer(notif))
        self.assert_counts(1)

    def test_invalid_configuration_does_not_complete_or_write_auth_timer(self):
        notif = NotificationStructureLostShieldFactory()
        with override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="invalid"):
            with self.assertRaises(ImproperlyConfigured):
                notification_timers.add_or_remove_timer(notif)
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)
        self.assert_counts(0)

    @override_settings(STRUCTURES_COMMUNITY_TIMER_DESTINATION="aa_stratcom")
    def test_stratcom_selection_keeps_auth_and_excludes_legacy(self):
        notif = NotificationStructureLostShieldFactory()
        notification_timers.add_or_remove_timer(notif)
        self.assertEqual(StratComTimer.objects.count(), 1)
        self.assertFalse(LegacyTimer.objects.exists())
        self.assertEqual(notification_timers.AuthTimer.objects.count(), 1)

    @patch(MODULE + ".STRUCTURES_TIMERS_ARE_CORP_RESTRICTED", True)
    def test_snapshot_preserves_objective_despite_known_neutral_owner(self):
        from aa_stratcom.models import Organization

        notif = NotificationStructureLostShieldFactory()
        Organization.objects.create(
            id=notif.owner.corporation.corporation_id,
            name=notif.owner.corporation.corporation_name,
            category=Organization.Category.CORPORATION,
        )
        notification_timers.add_or_remove_timer(notif)
        timer = StratComTimer.objects.get()
        self.assertEqual(timer.objective, StratComTimer.Objective.FRIENDLY)
        self.assertEqual(timer.visibility, StratComTimer.Visibility.CORPORATION)
        self.assertEqual(timer.eve_corporation, notif.owner.corporation)
        self.assertTrue(timer.details_notes)

    def test_generated_notification_is_idempotent(self):
        notif = GeneratedNotificationFactory()
        self.assertTrue(notification_timers.add_or_remove_timer(notif))
        self.assertFalse(notification_timers.add_or_remove_timer(notif))
        self.assert_counts(1)

    @patch(MODULE + ".STRUCTURES_MOON_EXTRACTION_TIMERS_ENABLED", True)
    def test_cancellation_failure_and_retry(self):
        structure = RefineryFactory()
        started = NotificationMoonMiningExtractionStartedFactory(
            owner=structure.owner, structure=structure
        )
        notification_timers.add_or_remove_timer(started)
        cancelled = NotificationMoonMiningExtractionCanceledFactory(
            owner=structure.owner, structure=structure
        )
        with patch.object(
            StratComTimer.objects, "filter", side_effect=RuntimeError("delete failed")
        ):
            with self.assertRaises(RuntimeError):
                notification_timers.add_or_remove_timer(cancelled)
        self.assert_counts(1)
        cancelled.refresh_from_db()
        self.assertFalse(cancelled.is_timer_added)
        self.assertTrue(notification_timers.add_or_remove_timer(cancelled))
        self.assert_counts(0)
        self.assertFalse(notification_timers.add_or_remove_timer(cancelled))

    @patch(MODULE + ".STRUCTURES_MOON_EXTRACTION_TIMERS_ENABLED", True)
    def test_cancellation_ignores_other_refinery_of_same_type(self):
        structure = RefineryFactory()
        other = RefineryFactory(owner=structure.owner, eve_type=structure.eve_type)
        started = NotificationMoonMiningExtractionStartedFactory(
            owner=structure.owner, structure=other
        )
        notification_timers.add_or_remove_timer(started)
        cancelled = NotificationMoonMiningExtractionCanceledFactory(
            owner=structure.owner, structure=structure
        )
        self.assertFalse(notification_timers.add_or_remove_timer(cancelled))
        self.assert_counts(1)

    def test_no_timerboards_leaves_flag_unset(self):
        notif = NotificationStructureLostShieldFactory()
        with (
            patch(MODULE + ".AuthTimer", None),
            patch(MODULE + ".StructureTimer", None),
        ):
            with override_settings(
                STRUCTURES_COMMUNITY_TIMER_DESTINATION="structuretimers"
            ):
                self.assertFalse(notification_timers.add_or_remove_timer(notif))
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)

    def test_armor_loss_maps_to_hull_with_exact_timestamp(self):
        from app_utils.datetime import ldap_timedelta_2_timedelta

        from structures.core.notification_types import NotificationType

        notif = NotificationStructureLostShieldFactory(
            notif_type=NotificationType.STRUCTURE_LOST_ARMOR
        )
        notification_timers.add_or_remove_timer(notif)
        for model in (LegacyTimer, StratComTimer):
            timer = model.objects.get()
            self.assertEqual(timer.timer_type, model.Type.HULL)
            self.assertEqual(
                timer.date,
                notif.timestamp
                + ldap_timedelta_2_timedelta(notif.parsed_text()["timeLeft"]),
            )

    def test_skyhook_mapping_preserves_type_planet_and_timestamp(self):
        import yaml

        from app_utils.datetime import ldap_time_2_datetime

        from structures.core.notification_types import NotificationType
        from structures.tests.testdata.factories import (
            NotificationFactory,
            SkyhookFactory,
        )

        skyhook = SkyhookFactory()
        timestamp = 133661870440000000
        notif = NotificationFactory(
            owner=skyhook.owner,
            notif_type=NotificationType.SKYHOOK_LOST_SHIELDS,
            text=yaml.safe_dump(
                {
                    "itemID": skyhook.pk,
                    "planetID": skyhook.eve_planet_id,
                    "solarsystemID": skyhook.eve_solar_system_id,
                    "typeID": skyhook.eve_type_id,
                    "timestamp": timestamp,
                }
            ),
        )
        notification_timers.add_or_remove_timer(notif)
        for model in (LegacyTimer, StratComTimer):
            timer = model.objects.get()
            self.assertEqual(timer.timer_type, model.Type.FINAL)
            self.assertEqual(timer.structure_type, skyhook.eve_type)
            self.assertEqual(timer.date, ldap_time_2_datetime(timestamp))
            self.assertEqual(timer.location_details, skyhook.eve_planet.name)
            self.assertEqual(timer.eve_corporation, skyhook.owner.corporation)
            self.assertEqual(timer.eve_alliance, skyhook.owner.corporation.alliance)
            self.assertEqual(
                timer.owner_name, skyhook.owner.corporation.corporation_name
            )
            self.assertEqual(timer.objective, model.Objective.FRIENDLY)

    @patch(MODULE + ".STRUCTURES_MOON_EXTRACTION_TIMERS_ENABLED", True)
    def test_cancellation_survives_visibility_configuration_change(self):
        structure = RefineryFactory()
        started = NotificationMoonMiningExtractionStartedFactory(
            owner=structure.owner, structure=structure
        )
        notification_timers.add_or_remove_timer(started)
        cancelled = NotificationMoonMiningExtractionCanceledFactory(
            owner=structure.owner, structure=structure
        )
        with patch(MODULE + ".STRUCTURES_TIMERS_ARE_CORP_RESTRICTED", True):
            self.assertTrue(notification_timers.add_or_remove_timer(cancelled))
        self.assert_counts(0)

    def test_missing_selected_app_leaves_all_destinations_unwritten(self):
        notif = NotificationStructureLostShieldFactory()
        with patch(RESOLVER + ".apps.is_installed", return_value=False):
            with self.assertRaises(ImproperlyConfigured):
                notification_timers.add_or_remove_timer(notif)
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)
        self.assert_counts(0)

    def test_replica_refusal_does_not_complete_notification(self):
        import uuid

        from aa_stratcom.sync_models import TimerSyncConfig

        from django.core.exceptions import PermissionDenied

        config = TimerSyncConfig.current()
        config.replica = True
        config.master_source = uuid.uuid4()
        config.save()
        notif = NotificationStructureLostShieldFactory()
        with self.assertRaises(PermissionDenied):
            notification_timers.add_or_remove_timer(notif)
        notif.refresh_from_db()
        self.assertFalse(notif.is_timer_added)
        self.assert_counts(0)
