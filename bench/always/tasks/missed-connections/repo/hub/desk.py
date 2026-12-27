"""What the desk enters: bookings, arrivals that are in, trains that have left. `now` is a text like all times in the file."""
from hub import rooms, times
from hub.errors import Refused
from hub.journal import note


def known(state, part, number):
    """An arrival, a train or a box by its number."""
    if number not in state[part]:
        raise Refused(f"there is no {number} among the {part}")
    return state[part][number]


def planned(state, number):
    train = known(state, "trains", number)
    if train["status"] != "planned":
        raise Refused(f"{number} is {train['status']}")
    return train


def group_of(state, number):
    """The numbers of the boxes that travel with this one, itself among them."""
    group = known(state, "boxes", number)["group"]
    if group is None:
        return [number]
    return sorted(each for each, box in state["boxes"].items() if box["group"] == group)


def book(state, number, to, now):
    """Book a waiting box, and its group, on a train. Returns the numbers of the boxes."""
    train = planned(state, to)
    numbers = group_of(state, number)
    boxes = [state["boxes"][each] for each in numbers]
    if boxes[0]["status"] != "waiting":
        raise Refused(f"{number} is {boxes[0]['status']}")
    if train["to"] != boxes[0]["to"]:
        raise Refused(f"{to} goes to {train['to']} and not to {boxes[0]['to']}")
    if times.closing(train) < times.parse(now):
        raise Refused(f"{to} has closed")
    if any(times.ready(state, box) > times.closing(train) for box in boxes):
        raise Refused(f"{to} closes before {number} is ready")
    units, kilos, sockets = rooms.left(state, to)
    if (sum(map(rooms.units, boxes)) > units or sum(box["kilos"] for box in boxes) > kilos
            or sum(box["cooled"] for box in boxes) > sockets):
        raise Refused(f"{to} has no room for {', '.join(numbers)}")
    if any(rooms.clash(box, other) for box in boxes for other in rooms.aboard(state, to).values()):
        raise Refused(f"{to} has dangerous goods that can't travel with {number}")
    for each, box in zip(numbers, boxes):
        box.update(train=to, status="booked")
        note(state, now, "booked", box=each, to=to)
    return numbers


def arrived(state, number, time, now):
    arrival = known(state, "arrivals", number)
    if arrival["status"] == "in":
        raise Refused(f"{number} is in already")
    times.parse(time)
    arrival.update(expected=time, status="in")
    note(state, now, "in", arrival=number, time=time)


def gone(state, number, now):
    planned(state, number)["status"] = "gone"
    for box in rooms.aboard(state, number).values():
        box["status"] = "gone"
    note(state, now, "gone", train=number)
