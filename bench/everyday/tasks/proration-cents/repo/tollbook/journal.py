"""Reads an account file. docs/invoice-format.md has its fields, and what a journal may hold."""
import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Tuple

from tollbook import zones
from tollbook.catalog import Catalog
from tollbook.errors import JournalError
from tollbook.periods import INTERVALS

FIELDS = {
    "start": {"plan", "seats"},
    "change": {"plan", "seats"},
    "coupon": {"percent"},
    "coupon_end": set(),
    "addon": {"addon"},
    "addon_end": {"addon"},
    "cancel": set(),
}


@dataclass(frozen=True)
class Entry:
    """One line of the journal, with the day it was made in the account's time zone."""
    day: dt.date
    type: str
    data: Dict[str, Any]


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    zone: str
    currency: str
    region: str
    interval: str
    entries: Tuple[Entry, ...]

    @property
    def anchor(self) -> dt.date:
        """The first day of the first period."""
        return self.entries[0].day


def _checked(raw: Dict[str, Any], n: int, catalog: Catalog) -> Dict[str, Any]:
    kind = raw.get("type")
    if kind not in FIELDS:
        raise JournalError(f"entry {n} has an unknown type: {kind!r}")
    if (kind == "start") != (n == 1):
        raise JournalError("a journal begins with its one start entry")
    data = {k: v for k, v in raw.items() if k not in ("at", "type", "by", "note")}
    if set(data) != FIELDS[kind]:
        raise JournalError(f"entry {n}, a {kind}, needs {sorted(FIELDS[kind])} and has {sorted(data)}")
    if "plan" in data and not catalog.is_plan(data["plan"]):
        raise JournalError(f"entry {n} names no plan of ours: {data['plan']!r}")
    if "seats" in data and not (type(data["seats"]) is int and data["seats"] > 0):
        raise JournalError(f"entry {n} has no whole number of seats: {data['seats']!r}")
    if "percent" in data and not (type(data["percent"]) is int and 0 < data["percent"] <= 100):
        raise JournalError(f"entry {n} has no percentage from 1 to 100: {data['percent']!r}")
    if "addon" in data and not catalog.is_addon(data["addon"]):
        raise JournalError(f"entry {n} names no add-on of ours: {data['addon']!r}")
    return data


def parse(raw: Dict[str, Any], catalog: Catalog) -> Account:
    """The account that a file's JSON describes. Raises JournalError where it breaks a rule."""
    try:
        journal = raw["journal"]
        account_id, zone, currency = raw["account"], raw["timezone"], raw["currency"]
        region, interval = raw["tax_region"], raw["interval"]
    except KeyError as missing:
        raise JournalError(f"an account file needs {missing}") from None
    if interval not in INTERVALS:
        raise JournalError(f"{account_id} is billed per {interval!r}, which we don't do")
    if not journal:
        raise JournalError(f"{account_id} has an empty journal")
    catalog.tax_name(region)
    moments = [zones.moment(entry.get("at")) for entry in journal]
    if moments != sorted(moments):
        raise JournalError(f"{account_id}: the journal isn't in order of time")
    entries = []
    for n, (entry, day) in enumerate(zip(journal, zones.days(moments, zone)), 1):
        if entries and entries[-1].type == "cancel":
            raise JournalError(f"{account_id}: entry {n} comes after the cancellation")
        entries.append(Entry(day, entry.get("type"), _checked(entry, n, catalog)))
    return Account(account_id, raw.get("name", account_id), zone, currency, region, interval, tuple(entries))


def read(path: Path) -> Dict[str, Any]:
    """An account file's JSON, as `parse` takes it."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise JournalError(f"can't read {path}: {error}") from None
