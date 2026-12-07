"""How fraud shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def assessment_summary(assessment):
    return {
        "assessment_id": assessment.assessment_id,
        "order_id": assessment.order_id,
        "score": assessment.score,
        "status": assessment.status,
    }


def assessments_csv(rows):
    header = "assessment_id,order_id,score,decision,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def case_summary(case):
    return {
        "case_id": case.case_id,
        "order_id": case.order_id,
        "analyst": case.analyst,
        "status": case.status,
    }


def cases_csv(rows):
    header = "case_id,order_id,analyst,priority,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
