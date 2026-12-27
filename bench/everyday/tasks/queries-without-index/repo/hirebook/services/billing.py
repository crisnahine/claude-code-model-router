"""From a returned booking to a paid invoice."""
import datetime

from hirebook.queries import audit, booking_lines, bookings, customers, invoices, outbox, payments
from hirebook.services import pricing

PAY_WITHIN = datetime.timedelta(days=30)


def bill(conn, booking_id, number, today):
    booking = bookings.get(conn, booking_id)
    customer = customers.get(conn, booking["customer_id"])
    hired = [(line["model"], line["daily_rate_cents"]) for line in booking_lines.for_booking(conn, booking_id)]
    lines, total = pricing.quote(hired, booking["starts_on"], booking["ends_on"])
    invoice_id = invoices.add(conn, number=number, customer_id=customer["id"], booking_id=booking_id, issued_on=today,
                              due_on=today + PAY_WITHIN, total_cents=total, sent_to=customer["email"])
    for line_no, (text, cents) in enumerate(lines, 1):
        invoices.add_line(conn, invoice_id, line_no, text, cents)
    if customer["email"]:
        outbox.add(conn, "mail", customer["email"], f"Invoice {number} is attached.", subject=f"Invoice {number}")
    bookings.set_status(conn, booking_id, "closed")
    audit.add(conn, None, "invoice", invoice_id, "issued")
    return invoice_id


def book_transfer(conn, transfer):
    """One transfer of the bank file. Says what became of it: "known", "matched" or "open"."""
    if payments.by_bank_ref(conn, transfer["bank_ref"]) or payments.by_bank_ref_no_spaces(conn, transfer["bank_ref"]):
        return "known"
    invoice = invoices.by_number(conn, transfer["text"]) if transfer["text"].strip() else None
    payments.add(conn, invoice_id=invoice["id"] if invoice else None, received_on=transfer["day"],
                 amount_cents=transfer["cents"], method="transfer", bank_ref=transfer["bank_ref"])
    if invoice is None:
        return "open"
    invoices.add_paid(conn, invoice["id"], transfer["cents"])
    return "matched"


def hold_late_payers(conn, days=45):
    late = {row["customer_id"] for row in invoices.late(conn, days)}
    return customers.set_credit_hold(conn, late, True) if late else 0
