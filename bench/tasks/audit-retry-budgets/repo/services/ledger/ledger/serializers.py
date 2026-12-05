"""How ledger shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def entry_summary(entry):
    return {
        "entry_id": entry.entry_id,
        "account_id": entry.account_id,
        "amount_cents": entry.amount_cents,
        "status": entry.status,
    }


def entries_csv(rows):
    header = "entry_id,account_id,amount_cents,currency,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def period_summary(period):
    return {
        "period_id": period.period_id,
        "month": period.month,
        "closed_by": period.closed_by,
        "status": period.status,
    }


def periods_csv(rows):
    header = "period_id,month,closed_by,entries,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
