"""The branches, from data/branches.json."""
import json
from dataclasses import dataclass
from datetime import date, time
from typing import Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import BadData, DaybookError


@dataclass(frozen=True)
class Branch:
    id: str
    name: str
    country: str
    currency: str
    zone: ZoneInfo
    till_zone: ZoneInfo
    opened: date
    day_starts: Tuple[Tuple[date, time], ...]

    def start_time(self, day: date) -> time:
        """The start time that holds for the trading day of this date."""
        held = self.day_starts[0][1]
        for since, at in self.day_starts:
            if since <= day:
                held = at
        return held


def _zone(path, name) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise BadData(path, None, f"no such time zone: {name}") from None


def load(data) -> dict:
    """All branches by ID, in the order of the file."""
    path = data / "branches.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DaybookError(f"{data} has no branches.json") from None
    except ValueError as error:
        raise BadData(path, None, f"not JSON: {error}") from None
    found = {}
    for row in rows:
        try:
            starts = tuple((date.fromisoformat(s["from"]), time.fromisoformat(s["at"])) for s in row["day_starts"])
            branch = Branch(id=row["id"], name=row["name"], country=row["country"], currency=row["currency"],
                            zone=_zone(path, row["zone"]), till_zone=_zone(path, row.get("till_zone") or row["zone"]),
                            opened=date.fromisoformat(row["opened"]), day_starts=starts)
        except (KeyError, ValueError) as error:
            raise BadData(path, None, f"branch {row.get('id', '?')}: {error!r}") from None
        if not starts or starts[0][0] != branch.opened or list(starts) != sorted(starts):
            raise BadData(path, None, f"branch {branch.id}: day_starts must begin on the opening date, oldest first")
        if branch.id in found:
            raise BadData(path, None, f"branch {branch.id} is there twice")
        found[branch.id] = branch
    return found


def get(data, branch_id: str) -> Branch:
    found = load(data)
    if branch_id not in found:
        raise DaybookError(f"no branch {branch_id!r}; there are {', '.join(found)}")
    return found[branch_id]


def require_open(branch: Branch, day: date) -> None:
    if day < branch.opened:
        raise DaybookError(f"{branch.id} opened on {branch.opened}")


def last_change(branch: Branch) -> Optional[date]:
    """Since when the present start time holds, or None if it never changed."""
    return branch.day_starts[-1][0] if len(branch.day_starts) > 1 else None
