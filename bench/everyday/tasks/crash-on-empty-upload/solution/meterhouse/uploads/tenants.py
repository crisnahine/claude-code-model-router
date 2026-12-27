"""The list of tenants of a site. A file is the whole list: whoever isn't in it has moved out."""
import csv
import io

from meterhouse import periods
from meterhouse.errors import Refused
from meterhouse.uploads import body

COLUMNS = ("unit", "name", "moved_in")


def take(store, site, request, now):
    today = now.date().isoformat()
    listed = _listed(body.text_of(request), {meter["unit"] for meter in store.meters(site).values()})
    here = {tenant["unit"]: tenant for tenant in store.tenants(site)}
    new = left = 0
    for unit, tenant in here.items():
        if unit not in listed or listed[unit]["name"] != tenant["name"]:
            store.move_out(tenant["id"], today)
            left += 1
    for unit, tenant in listed.items():
        if unit in here and here[unit]["name"] == tenant["name"]:
            store.correct_tenant(here[unit]["id"], tenant["email"], tenant["moved_in"])
        else:
            store.move_in(site, unit, tenant["name"], tenant["email"], tenant["moved_in"])
            new += 1
    return {"rows": len(listed), "new": new, "left": left}


def _listed(text, units):
    """The tenants of the file by their unit."""
    reader = csv.reader(io.StringIO(text, newline=""))
    lines = [(reader.line_num, [" ".join(cell.split()) for cell in cells]) for cells in reader]
    (_, header), rows = body.header_and_rows([(number, cells) for number, cells in lines if any(cells)])
    names = body.named(header, COLUMNS)
    listed = {}
    for line, cells in rows:
        row = dict(zip(names, cells))
        unit = row.get("unit", "")
        if unit not in units:
            raise Refused("bad_row", line, problem=f"There is no unit {unit or 'without a name'} at this site.")
        if unit in listed:
            raise Refused("bad_row", line, problem=f"Unit {unit} is in the file twice.")
        if not row.get("name"):
            raise Refused("bad_row", line, problem=f"Unit {unit} has no name.")
        email = row.get("email", "")
        if email and (email.count("@") != 1 or email[0] == "@" or email[-1] == "@"):
            raise Refused("bad_row", line, problem=f"{email!r} isn't an address for mail.")
        try:
            moved_in = periods.day(row.get("moved_in", "")).isoformat()
        except ValueError as problem:
            raise Refused("bad_row", line, problem=f"{problem}.") from None
        listed[unit] = {"name": row["name"], "email": email, "moved_in": moved_in}
    return listed
