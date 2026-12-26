"""Figures for the office, as CSV text."""
import csv
import io

from stallbook import money


def _csv(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def occupancy(app, day):
    """How full each market is on a day: pitches, held, confirmed, and the share taken."""
    rows = []
    for market in app.markets.all():
        pitches = len(app.markets.pitches(market["id"]))
        bookings = app.bookings.find(market_id=market["id"], day=day)
        held = sum(booking["status"] == "held" for booking in bookings)
        confirmed = sum(booking["status"] == "confirmed" for booking in bookings)
        if held or confirmed:
            rows.append((market["id"], market["name"], pitches, held, confirmed,
                         f"{(held + confirmed) * 100 // pitches}%"))
    return _csv(("market", "name", "pitches", "held", "confirmed", "taken"), rows)


def takings(app, first, last):
    """Paid invoices by market and ledger code, for market days from `first` to `last`, both included."""
    rows = app.db.all(
        "SELECT m.id AS market, m.name AS name, l.ledger_code AS code, SUM(l.amount) AS amount"
        " FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id JOIN bookings b ON b.id = i.booking_id"
        " JOIN markets m ON m.id = b.market_id"
        " WHERE i.status IN ('paid', 'kept') AND b.day BETWEEN ? AND ?"
        " GROUP BY m.id, l.ledger_code ORDER BY m.id, l.ledger_code", (first, last))
    return _csv(("market", "name", "ledger code", "amount"),
                [(row["market"], row["name"], row["code"], money.text(row["amount"])) for row in rows])


def unpaid(app):
    """Open invoices, the nearest market day first."""
    rows = app.db.all(
        "SELECT i.id, i.total, b.day, b.pitch, t.name, t.email FROM invoices i JOIN bookings b ON b.id = i.booking_id"
        " JOIN traders t ON t.id = b.trader_id WHERE i.status = 'open' ORDER BY b.day, i.id")
    return _csv(("invoice", "day", "pitch", "trader", "email", "amount"),
                [(row["id"], row["day"], row["pitch"], row["name"], row["email"], money.text(row["total"]))
                 for row in rows])
