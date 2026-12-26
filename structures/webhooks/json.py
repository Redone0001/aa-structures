"""Preserve timestamp payloads already queued by Structures 4.1."""

import datetime as dt
import json

_FIELDS = ("year", "month", "day", "hour", "minute", "second", "microsecond")


class JSONDateTimeEncoder(json.JSONEncoder):
    """Store datetimes with the legacy queue marker and UTC offset."""

    def default(self, o):
        """Keep naive and aware timestamps distinct."""
        if not isinstance(o, dt.datetime):
            return super().default(o)
        offset = o.utcoffset()
        return {
            "__type__": "datetime",
            "tz": [o.tzname(), offset.total_seconds() if offset else None],
            **{name: getattr(o, name) for name in _FIELDS},
        }


def _decode_timestamp(obj):
    if obj.get("__type__") != "datetime":
        return obj
    name, offset = obj["tz"]
    zone = (
        dt.timezone(dt.timedelta(seconds=offset or 0))
        if name or offset is not None
        else None
    )
    return dt.datetime(*(obj[key] for key in _FIELDS), tzinfo=zone)


class JSONDateTimeDecoder(json.JSONDecoder):
    """Decode 4.1 and current webhook messages."""

    def __init__(self, **kwargs):
        """Restore timestamps within nested embed data."""
        super().__init__(object_hook=_decode_timestamp, **kwargs)
