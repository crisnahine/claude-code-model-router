"""How geo shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def place_summary(place):
    return {
        "place_id": place.place_id,
        "name": place.name,
        "country": place.country,
        "status": place.status,
    }


def places_csv(rows):
    header = "place_id,name,country,postcode,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def zone_summary(zone):
    return {
        "zone_id": zone.zone_id,
        "name": zone.name,
        "country": zone.country,
        "status": zone.status,
    }


def zones_csv(rows):
    header = "zone_id,name,country,radius_m,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
