"""How recommendations shapes what it returns."""


def page(items, number, size=50):
    if number < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (number - 1) * size
    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}


def money(cents, currency):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"


def feed_summary(feed):
    return {
        "feed_id": feed.feed_id,
        "customer_id": feed.customer_id,
        "slot": feed.slot,
        "status": feed.status,
    }


def feeds_csv(rows):
    header = "feed_id,customer_id,slot,size,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"


def experiment_summary(experiment):
    return {
        "experiment_id": experiment.experiment_id,
        "name": experiment.name,
        "variant": experiment.variant,
        "status": experiment.status,
    }


def experiments_csv(rows):
    header = "experiment_id,name,variant,traffic,status"
    out = [header]
    for row in rows:
        out.append(",".join(str(getattr(row, f)) for f in header.split(",")))
    return "\n".join(out) + "\n"
