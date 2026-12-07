"""How checkout shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def cart_summary(cart):
    return {
        "cart_id": cart.cart_id,
        "customer_id": cart.customer_id,
        "currency": cart.currency,
        "status": cart.status,
    }


def carts_csv(rows):
    header = "cart_id,customer_id,currency,total_cents,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def session_summary(session):
    return {
        "session_id": session.session_id,
        "cart_id": session.cart_id,
        "customer_id": session.customer_id,
        "status": session.status,
    }


def sessions_csv(rows):
    header = "session_id,cart_id,customer_id,step,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
