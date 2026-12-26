import datetime as dt
import json

from django.test import TestCase
from django.utils.timezone import now

from structures.webhooks.json import JSONDateTimeDecoder, JSONDateTimeEncoder


class TestJsonSerializer(TestCase):
    def test_encode_decode(self):
        my_dict = {"alpha": "hello", "bravo": now()}
        my_json = json.dumps(my_dict, cls=JSONDateTimeEncoder)
        my_dict_new = json.loads(my_json, cls=JSONDateTimeDecoder)
        self.assertDictEqual(my_dict, my_dict_new)

    def test_read_legacy_utc_embed_in_retry_queue(self):
        legacy = (
            '{"embeds":[{"timestamp":{"__type__":"datetime","year":2024,"month":1,"day":2,'
            '"hour":3,"minute":4,"second":5,"microsecond":6,"tz":["UTC",null]}}]}'
        )
        decoded = json.loads(legacy, cls=JSONDateTimeDecoder)
        self.assertEqual(
            decoded["embeds"][0]["timestamp"],
            dt.datetime(2024, 1, 2, 3, 4, 5, 6, tzinfo=dt.timezone.utc),
        )

    def test_preserve_offset_and_naive_time(self):
        values = [
            dt.datetime(2024, 3, 1),  # noqa: DTZ001 - legacy naive value
            dt.datetime(2024, 3, 1, tzinfo=dt.timezone(dt.timedelta(hours=-4))),
        ]
        self.assertEqual(
            json.loads(
                json.dumps(values, cls=JSONDateTimeEncoder), cls=JSONDateTimeDecoder
            ),
            values,
        )
