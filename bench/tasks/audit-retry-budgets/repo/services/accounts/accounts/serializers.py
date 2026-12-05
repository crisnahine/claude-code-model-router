"""How accounts shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def account_summary(account):
    return {
        "account_id": account.account_id,
        "email": account.email,
        "plan": account.plan,
        "status": account.status,
    }


def accounts_csv(rows):
    header = "account_id,email,plan,seats,country,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def member_summary(member):
    return {
        "member_id": member.member_id,
        "account_id": member.account_id,
        "email": member.email,
        "status": member.status,
    }


def members_csv(rows):
    header = "member_id,account_id,email,role,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
