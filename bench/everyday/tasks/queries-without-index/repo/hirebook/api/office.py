"""Credit control, the accountants and commercial."""
import datetime

from hirebook.queries import bookings, catalogue, invoices, payments, reports, sites


def month_of(day):
    """The first day of a month and the first of the next."""
    first = day.replace(day=1)
    return first, (first + datetime.timedelta(days=32)).replace(day=1)


def month(conn, user, day):
    first, next_first = month_of(day)
    return 200, {"invoices": invoices.issued_in(conn, first, next_first),
                 "received": payments.received_in(conn, first, next_first),
                 "by_depot": reports.revenue_by_depot(conn, first, next_first)}


def expected(conn, user, first, last):
    return 200, {"invoices": invoices.due_between(conn, first, last)}


def to_chase(conn, user):
    return 200, {"next": invoices.next_to_chase(conn), "all": len(invoices.late(conn))}


def statement(conn, user, customer_id, since):
    rows = reports.statement(conn, customer_id, since)
    return 200, {"rows": rows, "balance_cents": sum(row["cents"] for row in rows)}


def site_overview(conn, user, site_id):
    site = sites.get(conn, site_id)
    if site is None:
        return 404, {"error": "No such site."}
    return 200, {"site": site, "bookings": bookings.for_customer_or_site(conn, site["customer_id"], site_id)}


def price_gaps(conn, user):
    return 200, {"models": catalogue.models_without_bands(conn)}


def figures(conn, user, evening=False):
    return 200, reports.evening_figures(conn) if evening else reports.morning_figures(conn)
