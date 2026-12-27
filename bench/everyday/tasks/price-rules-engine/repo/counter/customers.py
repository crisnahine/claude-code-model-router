"""Customer accounts, from data/customers.csv."""
import csv
import datetime
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

from counter.errors import OrderError

PATH = Path(__file__).resolve().parent.parent / "data" / "customers.csv"
TIERS = ("Bronze", "Silver", "Gold")


@dataclass(frozen=True)
class Customer:
    id: str
    name: str
    tier: Optional[str]
    manager: str
    credit_limit: int
    terms_days: int
    opened: datetime.date
    town: str


@lru_cache(maxsize=None)
def customers():
    found = {}
    with open(PATH, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            tier = row["tier"] or None
            if tier is not None and tier not in TIERS:
                raise ValueError(f"{row['id']}: there is no tier {tier!r}")
            found[row["id"]] = Customer(id=row["id"], name=row["name"], tier=tier, manager=row["manager"],
                                        credit_limit=int(row["credit_limit"]), terms_days=int(row["terms_days"]),
                                        opened=datetime.date.fromisoformat(row["opened"]), town=row["town"])
    return found


def customer(account):
    try:
        return customers()[account]
    except (KeyError, TypeError):
        raise OrderError(f"no customer has the account {account!r}") from None
