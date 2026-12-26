"""Meter readings, as the caretakers and the reading service send them."""
import csv
import io

from meterhouse import amounts, periods
from meterhouse.errors import Refused
from meterhouse.uploads import body

COLUMNS = ("meter", "read_on", "value")


def take(store, site, request, now):
    rows = _rows(body.text_of(request))
    meters = store.meters(site)
    taken = {}
    for line, row in rows:
        reading = _reading(line, row, meters, now.date())
        key = reading["meter"], reading["read_on"]
        if key in taken:
            raise Refused("bad_row", line, problem=f"Meter {key[0]} has a second reading for {key[1]} in this file.")
        taken[key] = reading
    for (meter, read_on), reading in sorted(taken.items()):
        before = store.reading_before(meter, read_on)
        if before and reading["value"] < before["value"] and not reading["replaced"]:
            raise Refused("bad_row", reading["line"], problem=(
                f"Meter {meter} stood at {amounts.show(before['value'], 3)} on {before['read_on']}, so it can't be lower now."))
        store.save_reading(meter, read_on, reading["value"], reading["replaced"])
    days = sorted(read_on for _, read_on in taken)
    return {"rows": len(taken), "first": days[0], "last": days[-1]}


def _rows(text):
    """The number of its line and its cells by column, for each row."""
    reader = csv.reader(io.StringIO(text, newline=""))
    lines = [(reader.line_num, [cell.strip() for cell in cells]) for cells in reader]
    lines = [(number, cells) for number, cells in lines if any(cells)]
    (_, header), rows = body.header_and_rows(lines)
    names = body.named(header, COLUMNS)
    return [(number, dict(zip(names, cells))) for number, cells in rows]


def _reading(line, row, meters, today):
    meter = row.get("meter", "")
    if meter not in meters:
        raise Refused("bad_row", line, problem=f"There is no meter {meter or 'without a number'} at this site.")
    try:
        read_on = periods.day(row.get("read_on", ""))
        value = amounts.parse(row.get("value", ""), 3)
    except ValueError as problem:
        raise Refused("bad_row", line, problem=f"{problem}.") from None
    if read_on > today:
        raise Refused("bad_row", line, problem=f"{read_on} hasn't come yet.")
    note = row.get("note", "").lower()
    return {"line": line, "meter": meter, "read_on": read_on.isoformat(), "value": value, "replaced": note == "replaced"}
