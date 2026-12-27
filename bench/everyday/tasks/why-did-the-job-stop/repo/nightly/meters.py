"""The meters, from the database and as a CSV file."""
import csv
from typing import NamedTuple, Optional

LITRES = 1000


class Meter(NamedTuple):
    number: str
    area: str
    route: str
    digits: int
    daily_l: int
    last_value_l: int
    last_on: str
    last_kind: str
    removed_on: Optional[str] = None

    @property
    def span_l(self):
        """The litres after which the counter is back at zero."""
        return 10 ** self.digits * LITRES


def of_area(con, area):
    rows = con.execute("SELECT * FROM meters WHERE area = ? ORDER BY number", (area,))
    return {row["number"]: Meter(**{name: row[name] for name in Meter._fields}) for row in rows}


def write_csv(path, meters):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter=";", lineterminator="\n")
        out.writerow(Meter._fields)
        out.writerows(["" if value is None else value for value in meter] for meter in meters)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    whole = ("digits", "daily_l", "last_value_l")
    return {row["number"]: Meter(**{**row, **{name: int(row[name]) for name in whole},
                                    "removed_on": row["removed_on"] or None}) for row in rows}
