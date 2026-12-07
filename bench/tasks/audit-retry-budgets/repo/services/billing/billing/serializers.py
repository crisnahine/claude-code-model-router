"""How billing shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def charge_summary(charge):
    return {
        "charge_id": charge.charge_id,
        "account_id": charge.account_id,
        "amount_cents": charge.amount_cents,
        "status": charge.status,
    }


def charges_csv(rows):
    header = "charge_id,account_id,amount_cents,currency,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def credit_summary(credit):
    return {
        "credit_id": credit.credit_id,
        "account_id": credit.account_id,
        "amount_cents": credit.amount_cents,
        "status": credit.status,
    }


def credits_csv(rows):
    header = "credit_id,account_id,amount_cents,reason,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
