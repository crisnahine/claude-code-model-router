"""How inventory shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def stock_summary(stock):
    return {
        "stock_id": stock.stock_id,
        "sku": stock.sku,
        "warehouse": stock.warehouse,
        "status": stock.status,
    }


def stocks_csv(rows):
    header = "stock_id,sku,warehouse,quantity,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def transfer_summary(transfer):
    return {
        "transfer_id": transfer.transfer_id,
        "sku": transfer.sku,
        "source": transfer.source,
        "status": transfer.status,
    }


def transfers_csv(rows):
    header = "transfer_id,sku,source,quantity,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
