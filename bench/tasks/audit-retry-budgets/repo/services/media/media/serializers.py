"""How media shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def asset_summary(asset):
    return {
        "asset_id": asset.asset_id,
        "owner_id": asset.owner_id,
        "mime_type": asset.mime_type,
        "status": asset.status,
    }


def assets_csv(rows):
    header = "asset_id,owner_id,mime_type,size_bytes,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def album_summary(album):
    return {
        "album_id": album.album_id,
        "owner_id": album.owner_id,
        "title": album.title,
        "status": album.status,
    }


def albums_csv(rows):
    header = "album_id,owner_id,title,assets,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
