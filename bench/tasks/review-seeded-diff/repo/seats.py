"""Seat holds, and the seats-left figure shown with each event."""


class SoldOut(Exception):
    pass


def left(store, event_id):
    with store.lock:
        n = store.seats_left.get(event_id)
        if n is None:
            event = store.events[event_id]
            n = event["capacity"] - event["sold"]
            store.seats_left.put(event_id, n)
        return n


def hold(store, event_id, qty):
    with store.event_lock(event_id):
        event = store.events[event_id]
        if event["sold"] + qty > event["capacity"]:
            raise SoldOut(event["capacity"] - event["sold"])
        with store.lock:
            event["sold"] += qty
            store.seats_left.drop(event_id)


def release(store, event_id, qty):
    with store.event_lock(event_id):
        with store.lock:
            store.events[event_id]["sold"] -= qty
            store.seats_left.drop(event_id)
