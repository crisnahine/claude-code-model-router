"""How payments shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def payment_summary(payment):
    return {
        "payment_id": payment.payment_id,
        "order_id": payment.order_id,
        "amount_cents": payment.amount_cents,
        "status": payment.status,
    }


def payments_csv(rows):
    header = "payment_id,order_id,amount_cents,currency,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def payout_summary(payout):
    return {
        "payout_id": payout.payout_id,
        "merchant_id": payout.merchant_id,
        "amount_cents": payout.amount_cents,
        "status": payout.status,
    }


def payouts_csv(rows):
    header = "payout_id,merchant_id,amount_cents,currency,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
