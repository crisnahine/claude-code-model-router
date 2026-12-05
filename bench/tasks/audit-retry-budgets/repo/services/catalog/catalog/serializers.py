"""How catalog shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def product_summary(product):
    return {
        "product_id": product.product_id,
        "sku": product.sku,
        "title": product.title,
        "status": product.status,
    }


def products_csv(rows):
    header = "product_id,sku,title,category,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def variant_summary(variant):
    return {
        "variant_id": variant.variant_id,
        "product_id": variant.product_id,
        "sku": variant.sku,
        "status": variant.status,
    }


def variants_csv(rows):
    header = "variant_id,product_id,sku,color,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
