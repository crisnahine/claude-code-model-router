"""Cash sales at the door."""
import seats

MAX_PER_SALE = 10


def sell(store, event_id, qty, holder):
    if type(qty) is not int or not 1 <= qty <= MAX_PER_SALE:
        raise ValueError(f"qty must be 1 to {MAX_PER_SALE}")
    if type(holder) is not str or holder not in store.users:
        raise ValueError("no such account")
    seats.hold(store, event_id, qty)
    with store.lock:
        return [store.add_ticket(event_id, holder) for _ in range(qty)]
