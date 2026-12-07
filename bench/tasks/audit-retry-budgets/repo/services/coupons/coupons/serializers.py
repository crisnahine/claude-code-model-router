"""How coupons shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def coupon_summary(coupon):
    return {
        "coupon_id": coupon.coupon_id,
        "code": coupon.code,
        "percent_off": coupon.percent_off,
        "status": coupon.status,
    }


def coupons_csv(rows):
    header = "coupon_id,code,percent_off,max_uses,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def redemption_summary(redemption):
    return {
        "redemption_id": redemption.redemption_id,
        "coupon_id": redemption.coupon_id,
        "order_id": redemption.order_id,
        "status": redemption.status,
    }


def redemptions_csv(rows):
    header = "redemption_id,coupon_id,order_id,customer_id,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
