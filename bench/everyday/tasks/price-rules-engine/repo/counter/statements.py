"""Ages the open invoices of an account (docs/handbook/accounts.md)."""
import datetime

COLUMNS = ("not due", "to 30 days", "to 60 days", "older")


def column(due, today):
    late = (today - due).days
    if late <= 0:
        return "not due"
    if late <= 30:
        return "to 30 days"
    if late <= 60:
        return "to 60 days"
    return "older"


def statement(invoices, today):
    """The sum in each column. An invoice is a dict with due (a date), total and paid, both in pence."""
    sums = dict.fromkeys(COLUMNS, 0)
    for invoice in invoices:
        left = invoice["total"] - invoice.get("paid", 0)
        if left > 0:
            sums[column(invoice["due"], today)] += left
    return sums


def on_stop(invoices, today):
    return statement(invoices, today)["older"] > 0


def next_run(today):
    """The first of the next month."""
    return (today.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
