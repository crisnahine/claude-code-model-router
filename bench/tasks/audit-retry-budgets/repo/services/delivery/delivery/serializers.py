"""How delivery shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def slot_summary(slot):
    return {
        "slot_id": slot.slot_id,
        "depot_id": slot.depot_id,
        "starts_at": slot.starts_at,
        "status": slot.status,
    }


def slots_csv(rows):
    header = "slot_id,depot_id,starts_at,capacity,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def route_summary(route):
    return {
        "route_id": route.route_id,
        "depot_id": route.depot_id,
        "driver_id": route.driver_id,
        "status": route.status,
    }


def routes_csv(rows):
    header = "route_id,depot_id,driver_id,stops,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
