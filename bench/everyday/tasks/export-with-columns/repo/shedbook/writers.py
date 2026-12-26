"""Writes the rows of a table as CSV, JSON or text."""
import csv
import json

from shedbook import dates, money
from shedbook.columns import COLUMNS, DATE, MONEY, NUMBER, YES_NO, columns_of

LONGEST = 30  # characters of a cell in text; longer ones are cut


def cell(column, row):
    """A value as we show it to people and in CSV."""
    value = row[column.name]
    if column.kind == MONEY:
        return money.show(value)
    if column.kind == DATE:
        return dates.show(value)
    if column.kind == YES_NO:
        return "yes" if value else "no"
    return str(value)


def write_csv(what, rows, out, private=False):
    columns = columns_of(what, private)
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([column.name for column in columns])
    for row in rows:
        writer.writerow([cell(column, row) for column in columns])


def write_json(what, rows, out, private=False):
    """Numbers and yes/no keep their JSON type, an empty date is null, and money is text, so nobody rounds it."""
    entries = []
    for row in rows:
        entry = {}
        for column in COLUMNS[what]:
            if column.private and not private:
                continue
            value = row[column.name]
            if column.kind in (MONEY, DATE):
                value = cell(column, row) or None
            entry[column.name] = value
        entries.append(entry)
    json.dump({"table": what, "count": len(entries), "rows": entries}, out, ensure_ascii=False, indent=1)
    out.write("\n")


def write_text(what, rows, out, private=False):
    """A table with even columns, numbers to the right, and a last line that counts the rows."""
    columns = columns_of(what, private)
    lines = [[_cut(cell(column, row)) for column in columns] for row in rows]
    widths = [max(len(text) for text in texts) for texts in zip([column.title for column in columns], *lines)]
    for line in [[column.title for column in columns], ["-" * width for width in widths]] + lines:
        cells = [text.rjust(width) if column.kind in (NUMBER, MONEY) else text.ljust(width)
                 for column, text, width in zip(columns, line, widths)]
        out.write("  ".join(cells).rstrip() + "\n")
    out.write(f"\n{len(rows)} {what}\n")


def _cut(text):
    return text if len(text) <= LONGEST else text[:LONGEST - 3].rstrip() + "..."


WRITERS = {"csv": write_csv, "json": write_json, "text": write_text}


def write(form, what, rows, out, private=False):
    WRITERS[form](what, rows, out, private)
