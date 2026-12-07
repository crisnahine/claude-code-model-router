"""How pricing shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def price_summary(price):
    return {
        "price_id": price.price_id,
        "sku": price.sku,
        "amount_cents": price.amount_cents,
        "status": price.status,
    }


def prices_csv(rows):
    header = "price_id,sku,amount_cents,currency,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def rule_summary(rule):
    return {
        "rule_id": rule.rule_id,
        "name": rule.name,
        "percent_off": rule.percent_off,
        "status": rule.status,
    }


def rules_csv(rows):
    header = "rule_id,name,percent_off,priority,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
