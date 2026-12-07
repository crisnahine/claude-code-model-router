"""How tax shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def rate_summary(rate):
    return {
        "rate_id": rate.rate_id,
        "country": rate.country,
        "region": rate.region,
        "status": rate.status,
    }


def rates_csv(rows):
    header = "rate_id,country,region,percent,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def filing_summary(filing):
    return {
        "filing_id": filing.filing_id,
        "country": filing.country,
        "period": filing.period,
        "status": filing.status,
    }


def filings_csv(rows):
    header = "filing_id,country,period,total_cents,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
