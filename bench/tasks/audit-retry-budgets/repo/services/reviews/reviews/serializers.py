"""How reviews shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def review_summary(review):
    return {
        "review_id": review.review_id,
        "product_id": review.product_id,
        "customer_id": review.customer_id,
        "status": review.status,
    }


def reviews_csv(rows):
    header = "review_id,product_id,customer_id,rating,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def report_summary(report):
    return {
        "report_id": report.report_id,
        "review_id": report.review_id,
        "reporter_id": report.reporter_id,
        "status": report.status,
    }


def reports_csv(rows):
    header = "report_id,review_id,reporter_id,reason,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
