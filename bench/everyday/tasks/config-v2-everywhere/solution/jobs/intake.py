"""Checks the manifests that shops send in: one parcel a line, comma-separated."""
import datetime as dt
from decimal import Decimal, InvalidOperation

from confkit import v2

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class ManifestRefused(ValueError):
    """The whole manifest is refused."""


class Intake:
    def __init__(self, cfg):
        self._largest = cfg.integer("limits.max_size_bytes")
        self._most_lines = cfg.integer("limits.max_lines", unlimited=True)
        self._heaviest = cfg.decimal("limits.max_weight_kg")
        self._lightest = cfg.decimal("limits.min_weight_kg")
        self._columns = cfg.texts("columns")
        self._carriers = {code.lower(): name for code, name in cfg.table("carriers", "text").items()}
        self._repeat = cfg.duration("repeats.window") if cfg.has("repeats") else None
        hours, minutes = cfg.text("collection.cutoff").split(":")
        self._cutoff = dt.time(int(hours), int(minutes))
        self._closed = {dt.date.fromisoformat(day) for day in cfg.texts("calendar.closed")}
        self._weekend = {DAYS.index(day) for day in cfg.texts("calendar.weekend")}
        cfg.done()

    def carrier(self, code):
        """The carrier's name for its code, or None."""
        return self._carriers.get(code.lower())

    def collected_on(self, received):
        """The day of collection: the day of receipt before the cutoff, else the day after, moved on to a day on which
        we are open."""
        day = received.date()
        if received.time() >= self._cutoff:
            day += dt.timedelta(days=1)
        while day.weekday() in self._weekend or day in self._closed:
            day += dt.timedelta(days=1)
        return day

    def _fault(self, row, received, seen):
        if self.carrier(row["carrier"]) is None:
            return "unknown carrier"
        try:
            weight = Decimal(row["weight"])
        except InvalidOperation:
            return "bad weight"
        if weight > self._heaviest:
            return "too heavy"
        if weight < self._lightest:
            return "too light"
        before = seen.get(row["ref"])
        if self._repeat is not None and before is not None and received - before < self._repeat:
            return "repeated"
        return None

    def check(self, manifest, received, seen=None):
        """A dict with accepted (refs), rejected ([line number, reason]) and collected_on. `seen` maps each ref that
        came in before to its time."""
        if len(manifest.encode("utf-8")) > self._largest:
            raise ManifestRefused("too large")
        lines = [line for line in manifest.splitlines() if line.strip()]
        if self._most_lines is not None and len(lines) > self._most_lines:
            raise ManifestRefused("too many lines")
        seen, accepted, rejected = dict(seen or {}), [], []
        for number, line in enumerate(lines, 1):
            cells = [cell.strip() for cell in line.split(",")]
            if len(cells) != len(self._columns):
                rejected.append([number, "wrong number of columns"])
                continue
            row = dict(zip(self._columns, cells))
            fault = self._fault(row, received, seen)
            if fault:
                rejected.append([number, fault])
                continue
            seen[row["ref"]] = received
            accepted.append(row["ref"])
        return {"accepted": accepted, "rejected": rejected, "collected_on": self.collected_on(received)}


def load(env, root=None, environ=None):
    return Intake(v2.load("intake", env, root, environ))
