"""New trains for the boxes that miss theirs. docs/missed-connections.md has the rules."""
from dataclasses import dataclass

from hub import rooms, times
from hub.desk import group_of, known, planned
from hub.errors import Refused
from hub.journal import note, tell

NEVER = "9999"


@dataclass
class Party:
    """Boxes that are rebooked together: a group, or one box."""
    numbers: list
    boxes: list
    express: bool
    missed: str
    to: str = None
    outcome: str = "waiting"

    @property
    def deliver_by(self):
        return min((box["deliver_by"] for box in self.boxes if box["deliver_by"]), default=None)

    def turn(self):
        """Sorts the parties into the order in which they get a train."""
        return (not self.express, self.deliver_by or NEVER, min(box["booked"] for box in self.boxes), self.numbers[0])


def late(state, number, time, now):
    """An arrival is expected at another time. Returns the parties that were rebooked, in the order of their turns."""
    arrival = known(state, "arrivals", number)
    if arrival["status"] == "in":
        raise Refused(f"{number} is in already")
    if times.parse(time) < times.parse(now):
        raise Refused(f"{time} is over already")
    arrival["expected"] = time
    note(state, now, "expected", arrival=number, time=time)
    missed = [each for each, box in state["boxes"].items()
              if box["arrival"] == number and box["status"] == "booked"
              and times.ready(state, box) > times.closing(state["trains"][box["train"]])]
    return _rebook(state, missed, now, f"{number} late", f"{number} is late")


def cancel(state, number, now):
    """A train doesn't run. Returns the parties that were rebooked, in the order of their turns."""
    planned(state, number)["status"] = "cancelled"
    note(state, now, "cancelled", train=number)
    missed = [each for each, box in rooms.aboard(state, number).items() if box["status"] == "booked"]
    return _rebook(state, missed, now, f"{number} cancelled", f"{number} is cancelled")


def _rebook(state, missed, now, because, subject):
    parties = sorted((_party(state, numbers) for numbers in {tuple(group_of(state, each)) for each in missed}), key=Party.turn)
    for party in parties:
        for box in party.boxes:
            box.update(train=None, status="waiting")
    for party in parties:
        party.to = _train_for(state, party, now)
        if party.to:
            by = party.deliver_by
            party.outcome = "late" if by and state["trains"][party.to]["arrives"] > by else "rebooked"
            for box in party.boxes:
                box.update(train=party.to, status="booked")
        for number in party.numbers:
            note(state, now, party.outcome, box=number, **{"from": party.missed}, to=party.to, because=because)
    _tell_customers(state, parties, now, subject)
    return parties


def _party(state, numbers):
    boxes = [state["boxes"][number] for number in numbers]
    express = state["customers"][boxes[0]["customer"]]["class"] == "express"
    return Party(list(numbers), boxes, express, boxes[0]["train"])


def _train_for(state, party, now):
    """The number of the train that a party gets, or None."""
    possible = {number: train for number, train in state["trains"].items() if _possible(state, party, number, train, now)}
    ordinary = {number: train for number, train in possible.items() if not train["fast"]}
    by = party.deliver_by
    in_time = [train for train in possible.values() if by and train["arrives"] <= by]
    may_go_fast = party.express or (in_time and all(train["fast"] for train in in_time))
    choice = possible if may_go_fast else ordinary
    # The latest departure first, and then by arrival, which leaves equal ones in that order.
    numbers = sorted(sorted(choice), key=lambda number: choice[number]["departs"], reverse=True)
    return min(numbers, key=lambda number: choice[number]["arrives"], default=None)


def _possible(state, party, number, train, now):
    closing = times.closing(train)
    if train["status"] != "planned" or train["to"] != party.boxes[0]["to"] or closing < times.parse(now):
        return False
    if any(times.ready(state, box) > closing for box in party.boxes):
        return False
    units, kilos, sockets = rooms.left(state, number)
    if (sum(map(rooms.units, party.boxes)) > units or sum(box["kilos"] for box in party.boxes) > kilos
            or sum(box["cooled"] for box in party.boxes) > sockets):
        return False
    there = rooms.aboard(state, number).values()
    return not any(rooms.clash(box, other) for box in party.boxes for other in there)


def _tell_customers(state, parties, now, subject):
    lines = {}
    for party in parties:
        for number, box in zip(party.numbers, party.boxes):
            lines.setdefault(box["customer"], []).append((number, _sentence(state, party, number, box)))
    for code, mine in sorted(lines.items()):
        count = "1 of your boxes is affected" if len(mine) == 1 else f"{len(mine)} of your boxes are affected"
        tell(state, now, code, f"{subject}: {count}", [line for _, line in sorted(mine)])


def _sentence(state, party, number, box):
    if not party.to:
        return f"{number} has no train to {box['to']} yet. We are looking for one."
    train = state["trains"][party.to]
    line = f"{number} goes on {party.to} and arrives in {train['to']} on {times.spoken(train['arrives'])}."
    return line + (" That is later than you asked for." if party.outcome == "late" else "")


def plan(parties):
    """What the desk gets to see."""
    return "\n".join(f"{number}  {party.missed} -> {party.to or '-'}  {party.outcome}"
                     for party in parties for number in party.numbers) or "Nothing to rebook."
