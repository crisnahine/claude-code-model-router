"""How documents shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def document_summary(document):
    return {
        "document_id": document.document_id,
        "account_id": document.account_id,
        "kind": document.kind,
        "status": document.status,
    }


def documents_csv(rows):
    header = "document_id,account_id,kind,size_bytes,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def template_summary(template):
    return {
        "template_id": template.template_id,
        "name": template.name,
        "locale": template.locale,
        "status": template.status,
    }


def templates_csv(rows):
    header = "template_id,name,locale,version,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
