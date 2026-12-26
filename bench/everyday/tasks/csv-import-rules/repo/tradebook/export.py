"""The nightly file for the invoicing program. Its columns and formats are that program's, not ours."""
import csv

from tradebook import money
from tradebook.record import is_closed

COLUMNS = ("CUSTNO", "NAME", "ADDR1", "ZIP", "CITY", "CTRY", "VAT", "CUR", "LIMIT", "TERMS", "CHANNEL", "MAIL", "BILLTO", "BLOCKED")


def row(record, today):
    return (
        record["ref"], record["name"].upper()[:40], record["street"], record["postcode"], record["city"].upper(),
        record["country"], record["vat_id"], record["currency"], money.plain(record["credit_limit"]),
        f"N{record['payment_days']:02d}", "E" if record["invoice_by"] == "email" else "P", record["email"],
        record["parent_ref"] or record["ref"], "Y" if is_closed(record, today) else "N",
    )


def write(store, path, today):
    """Write all customers and return how many there were. The program wants Windows-1252, and a question mark for what
    isn't in it."""
    records = store.all()
    with open(path, "w", encoding="cp1252", errors="replace", newline="") as file:
        writer = csv.writer(file, delimiter="|", lineterminator="\r\n")
        writer.writerow(COLUMNS)
        writer.writerows(row(record, today) for record in records)
    return len(records)
