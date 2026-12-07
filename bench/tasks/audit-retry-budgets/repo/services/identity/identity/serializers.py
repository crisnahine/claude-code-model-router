"""How identity shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def login_summary(login):
    return {
        "login_id": login.login_id,
        "user_id": login.user_id,
        "method": login.method,
        "status": login.status,
    }


def logins_csv(rows):
    header = "login_id,user_id,method,ip,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def token_summary(token):
    return {
        "token_id": token.token_id,
        "user_id": token.user_id,
        "scope": token.scope,
        "status": token.status,
    }


def tokens_csv(rows):
    header = "token_id,user_id,scope,expires_at,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
