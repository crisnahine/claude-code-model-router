"""Text for the screen in the shed and for the terminal: a list as a table, and the jobs as they came in."""
from slipway import money
from slipway.walk import walk

MONEY = {"price", "total"}
RIGHT = MONEY | {"number", "stock", "minimum", "hours", "job"}


def cell(field, value):
    if value is None:
        return "-"
    if field in MONEY:
        return money.show(value)
    if field == "hours":
        return f"{value:.2f}"
    if field == "opened":
        return value.replace("T", " ")
    return str(value)


def table(entries, fields=None):
    """Entries as lines of text, with a column for each field as wide as it has to be."""
    if not entries:
        return "Nothing.\n"
    fields = fields or list(entries[0])
    rows = [fields] + [[cell(field, entry[field]) for field in fields] for entry in entries]
    widths = [max(len(row[n]) for row in rows) for n in range(len(fields))]
    lines = []
    for row in rows:
        cells = [text.rjust(width) if field in RIGHT else text.ljust(width) for text, width, field in zip(row, widths, fields)]
        lines.append("  ".join(cells).rstrip())
    return "\n".join(lines) + "\n"


def board(get):
    """All jobs that aren't done, the newest first, for the screen beside the door."""
    entries = [job for job in walk(get, "jobs", 20, sort="-opened") if job["status"] != "done"]
    return table(entries, ["number", "boat", "work", "status", "due"])
