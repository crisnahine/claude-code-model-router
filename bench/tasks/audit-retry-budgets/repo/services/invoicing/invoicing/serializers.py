"""How invoicing shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def invoice_summary(invoice):
    return {
        "invoice_id": invoice.invoice_id,
        "account_id": invoice.account_id,
        "total_cents": invoice.total_cents,
        "status": invoice.status,
    }


def invoices_csv(rows):
    header = "invoice_id,account_id,total_cents,currency,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def reminder_summary(reminder):
    return {
        "reminder_id": reminder.reminder_id,
        "invoice_id": reminder.invoice_id,
        "channel": reminder.channel,
        "status": reminder.status,
    }


def reminders_csv(rows):
    header = "reminder_id,invoice_id,channel,attempt,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
