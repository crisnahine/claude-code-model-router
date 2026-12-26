"""The list for the board's spreadsheet: one line for a case, no names and no texts."""
import csv
import io

COLUMNS = ("number", "received", "mailbox", "team", "status", "tags", "messages", "first_answer")


def row(case):
    answered = case.first_answer()
    return {"number": case.number, "received": f"{case.received:%Y-%m-%d %H:%M}", "mailbox": case.mailbox.split("@")[0],
            "team": case.team, "status": case.status, "tags": " ".join(sorted(case.tags)), "messages": len(case.messages),
            "first_answer": f"{answered:%Y-%m-%d}" if answered else ""}


def as_csv(cases):
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(row(case) for case in cases)
    return out.getvalue()
