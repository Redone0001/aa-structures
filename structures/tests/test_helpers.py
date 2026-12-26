import datetime as dt

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from eveuniverse.models import EveEntity, EveType
from eveuniverse.tests.testdata.factories_2 import EveTypeFactory

from structures.admin import lines_sorted_html
from structures.app_settings import clean_setting
from structures.helpers import (
    datetime_almost_equal,
    floating_icon_with_text_html,
    get_or_create_esi_obj,
    get_or_create_eve_entity,
    get_or_create_eve_type,
    hours_until_deadline,
    humanize_number,
    is_absolute_url,
    ldap_time_2_datetime,
    ldap_timedelta_2_timedelta,
    link_html,
    timeuntil_str,
)

ICON_URL = "https://images.evetech.net/types/670/icon?size=64"


class TestDatetimeAlmostEqual(TestCase):
    def test_should_return_true(self):
        # given
        d1 = now() + dt.timedelta(hours=0, minutes=55)
        d2 = now() + dt.timedelta(hours=1, minutes=5)
        # when / then
        self.assertTrue(datetime_almost_equal(d1, d2, 3600))
        self.assertTrue(datetime_almost_equal(d2, d1, 3600))
        self.assertFalse(datetime_almost_equal(d2, d1, 60))
        self.assertFalse(datetime_almost_equal(d1, d2, 60))

    def test_should_return_false(self):
        # given
        d1 = now() + dt.timedelta(hours=0, minutes=55)
        d2 = now() + dt.timedelta(hours=1, minutes=5)
        # when / then
        self.assertFalse(datetime_almost_equal(d2, d1, 60))
        self.assertFalse(datetime_almost_equal(d1, d2, 60))

    def test_should_return_false_for_none_dates(self):
        # given
        d1 = now() + dt.timedelta(hours=0, minutes=55)
        # when / then
        self.assertFalse(datetime_almost_equal(d1, None, 3600))
        self.assertFalse(datetime_almost_equal(None, d1, 3600))


class TestHoursUntilDeadline(TestCase):
    def test_should_return_correct_value_for_two_datetimes(self):
        # given
        d1 = now()
        d2 = d1 - dt.timedelta(hours=3)
        # when / then
        self.assertEqual(hours_until_deadline(d1, d2), 3)

    def test_should_return_correct_value_for_one_datetimes(self):
        # given
        d1 = now() + dt.timedelta(hours=3)
        # when / then
        self.assertAlmostEqual(hours_until_deadline(d1), 3, delta=0.1)

    def test_should_raise_error_when_deadline_is_not_a_datetime(self):
        with self.assertRaises(TypeError):
            hours_until_deadline(None)


class TestIsAbsoluteUrl(TestCase):
    def test_should_detect_absolute_urls(self):
        cases = [
            ("https://www.google.com", True),
            ("http://www.google.com", True),
            ("www.google.com", False),
            ("", False),
            ("/abc/x", False),
            (None, False),
        ]
        for url, expected_result in cases:
            with self.subTest(url=url):
                self.assertIs(is_absolute_url(url), expected_result)


class TestGetOrCreateObjs(TestCase):
    def test_should_return_existing_obj_generic(self):
        # given
        obj = EveTypeFactory()
        # when
        obj_2 = get_or_create_esi_obj(EveType, id=obj.id)
        # then
        self.assertEqual(obj, obj_2)

    def test_should_return_existing_obj_type(self):
        # given
        obj = EveTypeFactory()
        # when
        obj_2 = get_or_create_eve_type(id=obj.id)
        # then
        self.assertEqual(obj, obj_2)

    def test_should_return_existing_obj_entity(self):
        # given
        obj = EveEntity.objects.create(
            id=99, name="test", category=EveEntity.CATEGORY_CHARACTER
        )
        # when
        obj_2 = get_or_create_eve_entity(id=obj.id)
        # then
        self.assertEqual(obj, obj_2)


class TestIconWithParagraphHtml(TestCase):
    def test_should_create_html_with_one_line(self):
        # when
        result = floating_icon_with_text_html(ICON_URL, ["Alpha"])
        # then
        expected = (
            '<p><img src="https://images.evetech.net/types/670/icon?size=64" '
            'class="floating-icon">Alpha</p>'
        )
        self.assertEqual(result, expected)

    def test_should_create_html_with_two_line(self):
        # when
        result = floating_icon_with_text_html("#", ["Alpha", "Bravo"])
        expected = '<p><img src="#" class="floating-icon">Alpha<br>Bravo</p>'
        self.assertEqual(result, expected)

    def test_should_create_html_and_detect_safe_strings(self):
        # when
        result = floating_icon_with_text_html(
            "#", [mark_safe('<a href="#">Alpha</a>'), "Bravo"]
        )
        expected = (
            '<p><img src="#" class="floating-icon"><a href="#">Alpha</a><br>Bravo</p>'
        )
        self.assertEqual(result, expected)

    def test_should_create_html_and_escape_unsafe_strings(self):
        # when
        result = floating_icon_with_text_html("#", ['<a href="#">Alpha</a>', "Bravo"])
        expected = (
            '<p><img src="#" class="floating-icon">'
            "&lt;a href=&quot;#&quot;&gt;Alpha&lt;/a&gt;<br>Bravo</p>"
        )
        self.assertEqual(result, expected)


class TestDisplayHelpers(SimpleTestCase):
    def test_filetime_preserves_microseconds(self):
        self.assertEqual(
            ldap_time_2_datetime(116444736001234560),
            dt.datetime(1970, 1, 1, microsecond=123456, tzinfo=dt.timezone.utc),
        )
        self.assertEqual(
            ldap_timedelta_2_timedelta(10_000_000), dt.timedelta(seconds=1)
        )

    def test_compact_duration_and_isk(self):
        self.assertEqual(timeuntil_str(dt.timedelta(seconds=-1)), "")
        self.assertEqual(
            timeuntil_str(dt.timedelta(days=1, minutes=2), show_seconds=False),
            "1d 0h 2m",
        )
        self.assertEqual(humanize_number(2_500_000_000), "2.5b")

    def test_html_escapes_values_and_preserves_static_markup(self):
        self.assertEqual(lines_sorted_html(["B & C", "<a>"]), "&lt;a&gt;<br>B &amp; C")
        self.assertIn("&lt;pilot&gt;", link_html("/corp/", "<pilot>"))

    @override_settings(STRUCTURES_ADD_TIMERS="no", STRUCTURES_TASKS_TIME_LIMIT=-2)
    def test_reject_invalid_settings(self):
        self.assertIs(clean_setting("STRUCTURES_ADD_TIMERS", True), True)
        self.assertEqual(clean_setting("STRUCTURES_TASKS_TIME_LIMIT", 7200), 0)
