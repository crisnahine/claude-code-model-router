"""How shipping shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def shipment_summary(shipment):
    return {
        "shipment_id": shipment.shipment_id,
        "order_id": shipment.order_id,
        "carrier": shipment.carrier,
        "status": shipment.status,
    }


def shipments_csv(rows):
    header = "shipment_id,order_id,carrier,weight_g,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def label_summary(label):
    return {
        "label_id": label.label_id,
        "shipment_id": label.shipment_id,
        "carrier": label.carrier,
        "status": label.status,
    }


def labels_csv(rows):
    header = "label_id,shipment_id,carrier,format,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
