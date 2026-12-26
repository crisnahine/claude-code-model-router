"""People from a CSV file into the desk's book."""
import csv

from .. import fields


def read(path):
    """[(line number, fields)] of the file. Raises ValueError with the line for a mistake."""
    found = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = csv.DictReader(fh)
        unknown = set(rows.fieldnames or ()) - set(fields.ALL)
        if unknown or "name" not in (rows.fieldnames or ()):
            raise ValueError(f"the first line has to name fields, with the name among them: {', '.join(rows.fieldnames or ())}")
        for row in rows:
            given = {field: value.split(";") if field in fields.LISTS else value for field, value in row.items() if value}
            try:
                if not given.get("name", "").strip():
                    raise ValueError("no name")
                found.append((rows.line_num, fields.clean(given)))
            except ValueError as err:
                raise ValueError(f"line {rows.line_num}: {err}") from None
    return found


def bring_in(book, people):
    """Adds them, and returns the lines of those whose address is there already."""
    known = {email for entry in book.changes()["entries"] for email in entry["fields"]["emails"]}
    skipped = []
    for line, person in people:
        emails = set(person.get("emails", ()))
        if emails & known:
            skipped.append((line, person["name"]))
            continue
        book.create(person)
        known |= emails
    return skipped
