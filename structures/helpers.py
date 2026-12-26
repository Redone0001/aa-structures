"""Helpers for Structures."""

import datetime as dt
from typing import Any
from urllib.parse import urljoin, urlparse

from django.conf import settings
from django.contrib.auth import get_user_model
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeText, mark_safe
from django.utils.timezone import now
from django.utils.translation import gettext as _
from eveuniverse.models import EveEntity, EveType

from allianceauth.notifications import notify


def hours_until_deadline(
    deadline: dt.datetime, start: dt.datetime | None = None
) -> float:
    """Currently remaining hours until a given deadline."""
    if not isinstance(deadline, dt.datetime):
        raise TypeError("deadline must be of type datetime")
    if not start:
        start = now()
    return (deadline - start).total_seconds() / 3600


def datetime_almost_equal(
    first: dt.datetime | None, second: dt.datetime | None, threshold: int
) -> bool:
    """True when first and second datetime are within threshold in seconds.
    False when first or second is None.
    """
    if not first or not second:
        return False
    dif = abs((first - second).total_seconds())
    return dif <= abs(threshold)


def is_absolute_url(url: str) -> bool:
    """Return True if URL is absolute else False."""
    return bool(urlparse(url).netloc)


def get_or_create_esi_obj(model_class: type, *args, **kwargs) -> Any:
    """Get or create an object from ESI and return it."""
    obj, _ = model_class.objects.get_or_create_esi(*args, **kwargs)
    return obj


def get_or_create_eve_entity(*args, **kwargs) -> EveEntity:
    """Get or create an EveEntity object from ESI and return it."""
    obj = get_or_create_esi_obj(EveEntity, *args, **kwargs)
    return obj


def get_or_create_eve_type(*args, **kwargs) -> EveType:
    """Get or create an EveEntity object from ESI and return it."""
    obj = get_or_create_esi_obj(EveType, *args, **kwargs)
    return obj


def floating_icon_with_text_html(
    icon_url: str, lines: list[str | SafeText]
) -> SafeText:
    """Return HTML for a multi-line paragraph with a floating icon on the left.

    HTML in lines will not be escaped if they are marked as safe.
    """
    icon_html = format_html(('<img src="{}" class="floating-icon">'), icon_url)
    text_html = format_html_join(mark_safe("<br>"), "{}", ((line,) for line in lines))
    result_html = format_html("<p>{}{}</p>", icon_html, text_html)
    return result_html


def bootstrap5_label_html(text: str, label: str = "default") -> str:
    """Return HTML for a Bootstrap 5 label."""
    return format_html('<span class="badge text-bg-{}">{}</span>', label, text)


DATETIME_FORMAT = "%Y-%m-%d %H:%M"
_FILETIME_EPOCH = dt.datetime(1601, 1, 1, tzinfo=dt.timezone.utc)


def ldap_time_2_datetime(ticks: int) -> dt.datetime:
    """Convert EVE's 100 ns ticks since 1601 to UTC without float timestamp loss."""
    return _FILETIME_EPOCH + ldap_timedelta_2_timedelta(ticks)


def ldap_timedelta_2_timedelta(ticks: int) -> dt.timedelta:
    """Convert a FILETIME interval to microsecond precision."""
    return dt.timedelta(microseconds=ticks // 10)


def timeuntil_str(duration: dt.timedelta, show_seconds: bool = True) -> str:
    """Format a positive fuel or online interval in compact EVE units."""
    remaining = int(duration.total_seconds())
    if remaining <= 0:
        return ""
    parts = []
    for unit, seconds in [(_("y"), 31536000), (_("mt"), 2592000), (_("d"), 86400)]:
        count, remaining = divmod(remaining, seconds)
        if count:
            parts.append(f"{count}{unit}")
    hours, remaining = divmod(remaining, 3600)
    minutes, seconds = divmod(remaining, 60)
    parts.extend([f"{hours}{_('h')}", f"{minutes}{_('m')}"])
    if show_seconds:
        parts.append(f"{seconds}{_('s')}")
    return " ".join(parts)


def humanize_number(value) -> str:
    """Abbreviate ISK amounts in embeds."""
    amount = float(value)
    for divisor, suffix in [(10**12, "t"), (10**9, "b"), (10**6, "m"), (1000, "k")]:
        if amount >= divisor:
            return f"{amount / divisor:,.1f}{suffix}"
    return f"{amount:,.1f}"


def chunks(values, size):
    """Split ESI request lists into bounded batches."""
    for start in range(0, len(values), size):
        yield values[start : start + size]


def notify_admins(message, title, level="info"):
    """Notify Auth superusers of owner and service changes."""
    for admin in get_user_model().objects.filter(is_superuser=True):
        notify(admin, title=title, message=message, level=level)


def _absolute_url(path):
    site = (
        getattr(settings, "SITE_URL", "")
        or settings.ESI_SSO_CALLBACK_URL.partition("/sso/callback")[0]
    )
    return urljoin(site, path)


def reverse_absolute(viewname, args=None):
    """Return a link to this site for a Discord embed."""
    return _absolute_url(reverse(viewname, args=args))


def static_file_absolute_url(path):
    """Resolve static assets through Django storage, preserving CDN URLs."""
    return _absolute_url(static(path))


def admin_boolean_icon_html(value):
    """Render a Django admin icon, leaving an unknown value blank."""
    if value is None:
        return None
    icon = "yes" if value else "no"
    return format_html(
        '<img src="{}" alt="{}">', static(f"admin/img/icon-{icon}.svg"), value
    )


def link_html(url, label):
    """Open an external EVE link in a separate tab."""
    return format_html('<a href="{}" target="_blank" rel="noopener">{}</a>', url, label)


def no_wrap_html(text):
    """Keep table values on a single line."""
    return format_html('<span class="text-nowrap">{}</span>', text)


def yesno_str(value):
    """Return a localized boolean label."""
    return _("yes") if value else _("no")


def yesnonone_str(value):
    """Leave unknown core status blank."""
    return "" if value is None else yesno_str(value)
