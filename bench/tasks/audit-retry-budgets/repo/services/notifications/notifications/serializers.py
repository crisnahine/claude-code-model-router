"""How notifications shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def message_summary(message):
    return {
        "message_id": message.message_id,
        "recipient": message.recipient,
        "channel": message.channel,
        "status": message.status,
    }


def messages_csv(rows):
    header = "message_id,recipient,channel,template,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def preference_summary(preference):
    return {
        "preference_id": preference.preference_id,
        "customer_id": preference.customer_id,
        "channel": preference.channel,
        "status": preference.status,
    }


def preferences_csv(rows):
    header = "preference_id,customer_id,channel,opted_in,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
