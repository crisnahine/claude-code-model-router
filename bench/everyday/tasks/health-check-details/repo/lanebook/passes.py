"""Passes with ten visits."""
from lanebook import clock, prices
from lanebook.errors import ApiError

VISITS = 10


def get(store, pass_id):
    row = store.one("SELECT * FROM passes WHERE id = ?", pass_id)
    if row is None:
        raise ApiError("not_found", f"there is no pass {pass_id}")
    used = [visit["day"] for visit in store.all("SELECT day FROM visits WHERE pass = ? ORDER BY day", pass_id)]
    return {"id": row["id"], "name": row["name"], "price_cents": row["price_cents"], "sold_at": row["sold_at"],
            "left": VISITS - len(used), "visits": used}


def sell(store, now, name, born):
    price = prices.of_pass(born, clock.local(now).year)
    return get(store, store.run("INSERT INTO passes (name, price_cents, sold_at) VALUES (?, ?, ?)", name, price, clock.stamp(now)))


def check_in(store, now, pass_id):
    """Takes a visit off the pass. The day is the one on the wall."""
    today = clock.local(now).date().isoformat()
    with store.transaction():
        card = get(store, pass_id)
        if today in card["visits"]:
            raise ApiError("visited_today", f"pass {pass_id} has been used today")
        if card["left"] == 0:
            raise ApiError("pass_empty", f"pass {pass_id} has no visits left")
        store.run("INSERT INTO visits (pass, day, at) VALUES (?, ?, ?)", pass_id, today, clock.stamp(now))
        return get(store, pass_id)
