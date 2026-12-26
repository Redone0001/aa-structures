import datetime as dt
import json
import unicodedata

from bs4 import BeautifulSoup
from markdown import markdown

from django.core.cache import cache
from django.test import TestCase

from allianceauth.utils.cache import get_redis_client


def json_response_to_python(response):
    return json.loads(response.content)


def response_text(response):
    return response.content.decode(response.charset)


def queryset_pks(queryset):
    return set(queryset.values_list("pk", flat=True))


def generate_invalid_pk(model):
    return (model.objects.order_by("-pk").values_list("pk", flat=True).first() or 0) + 1


def reset_celery_once_locks(app_label):
    client = get_redis_client()
    locks = list(client.scan_iter(match=f":*:qo_{app_label}.*"))
    if locks:
        client.delete(*locks)


def json_response_to_dict(response, key="id") -> dict:
    """Convert JSON response into dict by given key."""
    return {obj[key]: obj for obj in json_response_to_python(response)["data"]}


def datetime_to_ldap(my_dt: dt.datetime) -> int:
    """Return a standard datetime as ldap datetime."""
    return (
        ((my_dt - dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)).total_seconds())
        + 11644473600
    ) * 10000000


def markdown_to_plain(text: str) -> str:
    """Convert text in markdown to plain text."""
    html = markdown(text)
    text = "".join(BeautifulSoup(html, features="html.parser").find_all(string=True))
    return unicodedata.normalize("NFKD", text)


class TestCaseWithClearCache(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cache.clear()
