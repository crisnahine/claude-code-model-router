"""How loyalty shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def member_summary(member):
    return {
        "member_id": member.member_id,
        "customer_id": member.customer_id,
        "tier": member.tier,
        "status": member.status,
    }


def members_csv(rows):
    header = "member_id,customer_id,tier,points,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def reward_summary(reward):
    return {
        "reward_id": reward.reward_id,
        "member_id": reward.member_id,
        "points": reward.points,
        "status": reward.status,
    }


def rewards_csv(rows):
    header = "reward_id,member_id,points,kind,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
