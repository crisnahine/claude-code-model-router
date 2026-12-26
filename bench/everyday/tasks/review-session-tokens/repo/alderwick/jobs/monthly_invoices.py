"""Writes last month's invoices on the first of a month."""
import datetime as dt

from alderwick import clock, invoices


def run(conn):
    """Returns how many invoices it wrote: none on any other day."""
    today = clock.now().date()
    if today.day != 1:
        return 0
    last_month = today - dt.timedelta(days=1)
    return invoices.write_month(conn, last_month.year, last_month.month)
