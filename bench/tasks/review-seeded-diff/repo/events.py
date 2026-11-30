"""Events, and when they are on sale."""

SALES_CLOSE_MS = 60 * 60 * 1000


def create(store, name, capacity, price, starts_at):
    if type(name) is not str or not name.strip():
        raise ValueError("an event needs a name")
    if type(capacity) is not int or capacity < 1:
        raise ValueError("capacity must be a whole number above 0")
    if type(price) is not int or price < 0:
        raise ValueError("price is a whole number of cents")
    if type(starts_at) is not int:
        raise ValueError("starts_at is a time in milliseconds")
    event = {"id": store.new_id(), "name": name, "capacity": capacity, "sold": 0, "price": price,
             "starts_at": starts_at}
    with store.lock:
        store.events[event["id"]] = event
    return event


def on_sale(event, now):
    return now < event["starts_at"] - SALES_CLOSE_MS
