"""How search shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def query_summary(query):
    return {
        "query_id": query.query_id,
        "text": query.text,
        "locale": query.locale,
        "status": query.status,
    }


def queries_csv(rows):
    header = "query_id,text,locale,page,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def synonym_summary(synonym):
    return {
        "synonym_id": synonym.synonym_id,
        "term": synonym.term,
        "locale": synonym.locale,
        "status": synonym.status,
    }


def synonyms_csv(rows):
    header = "synonym_id,term,locale,weight,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
