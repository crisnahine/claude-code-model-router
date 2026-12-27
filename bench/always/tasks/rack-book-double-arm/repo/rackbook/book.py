"""The book: what lies where, and the commands that change it. docs/rack-book.md has the rules."""
from rackbook.racks import arms_from, span

UNDO = 50


class Refused(Exception):
    """A command that can't be done. The text is for the driver."""


class Book:
    """`bundles` has the place of each bundle, and `arms` says the same from the side of the racks."""

    def __init__(self, racks, bundles=None, arms=None, log=None):
        self.racks = racks
        self.bundles = bundles if bundles is not None else {}
        self.arms = arms if arms is not None else {}
        self.log = log if log is not None else []

    # The commands.

    def put(self, number, length, weight, rack, arm):
        if number in self.bundles:
            raise Refused(f"{number} is in the book already, at {self.where(number)}")
        if length < 1 or weight < 1:
            raise Refused("length and weight have to be more than nothing")
        self._check(length, weight, rack, arm, ())
        self._add(number, length, weight, [rack, arm])
        self._note("put", self._move(number, None, [rack, arm]))

    def take(self, number):
        bundle = self._known(number)
        self._note("take", self._move(number, [bundle["rack"], bundle["arm"]], None))
        self._drop(number)

    def shift(self, number, rack, arm):
        bundle = self._known(number)
        self._check(bundle["length"], bundle["weight"], rack, arm, (number,))
        move = self._move(number, [bundle["rack"], bundle["arm"]], [rack, arm])
        self._relocate(number, [rack, arm])
        self._note("shift", move)

    def swap(self, one, other):
        first, second = self._known(one), self._known(other)
        if one == other:
            raise Refused(f"{one} can't change places with itself")
        here, there = [first["rack"], first["arm"]], [second["rack"], second["arm"]]
        self._check(first["length"], first["weight"], *there, (one, other))
        self._check(second["length"], second["weight"], *here, (one, other))
        if here[0] == there[0] and set(arms_from(there[1], first["length"])) & set(arms_from(here[1], second["length"])):
            raise Refused(f"{one} and {other} would lie on the same arm")
        moves = [self._move(one, here, there), self._move(other, there, here)]
        self._drop(one)
        self._drop(other)
        self._add(one, first["length"], first["weight"], there)
        self._add(other, second["length"], second["weight"], here)
        self._note("swap", *moves)

    def undo(self):
        """Take back the last command. Returns its name."""
        if not self.log:
            raise Refused("there is nothing to take back")
        entry = self.log.pop()
        for move in reversed(entry["moves"]):
            if move["from"] is None:
                self._drop(move["number"])
            elif move["to"] is None:
                self._add(move["number"], move["length"], move["weight"], move["from"])
            else:
                self._relocate(move["number"], move["from"])
        return entry["what"]

    def where(self, number):
        """The place of a bundle in words."""
        bundle = self._known(number)
        first = bundle["arm"]
        return f"{bundle['rack']}, arms {first} to {first + span(bundle['length']) - 1}"

    # What the commands are made of.

    def _known(self, number):
        if number not in self.bundles:
            raise Refused(f"there is no bundle {number}")
        return self.bundles[number]

    def _check(self, length, weight, rack, arm, moving):
        """Refuse a place that a bundle can't have. The bundles in `moving` are no obstacle."""
        if rack not in self.racks:
            raise Refused(f"there is no rack {rack}")
        arms = arms_from(arm, length)
        if arms[0] < 1 or arms[-1] > self.racks[rack]["arms"]:
            raise Refused(f"{rack} has the arms 1 to {self.racks[rack]['arms']}, and this needs {arms[0]} to {arms[-1]}")
        if weight > self.racks[rack]["carries"] * len(arms):
            raise Refused(f"an arm of {rack} carries {self.racks[rack]['carries']} kg, and this is {weight} kg on {len(arms)} arms")
        lying = self.arms.get(rack, {})
        for each in arms:
            there = lying.get(str(each))
            if there is not None and there not in moving:
                raise Refused(f"{there} lies on arm {each} of {rack}")

    def _add(self, number, length, weight, place):
        rack, arm = place
        self.bundles[number] = {"length": length, "weight": weight, "rack": rack, "arm": arm}
        self._mark(number)

    def _drop(self, number):
        bundle = self.bundles.pop(number)
        self._clear(bundle["rack"], arms_from(bundle["arm"], bundle["length"]))

    def _relocate(self, number, place):
        """Give a bundle that is in the book another place."""
        bundle = self.bundles[number]
        rack, arms = bundle["rack"], arms_from(bundle["arm"], bundle["length"])
        bundle["rack"], bundle["arm"] = place
        self._mark(number)
        self._clear(rack, arms)

    def _mark(self, number):
        """Enter a bundle on its arms."""
        bundle = self.bundles[number]
        lying = self.arms.setdefault(bundle["rack"], {})
        for arm in arms_from(bundle["arm"], bundle["length"]):
            lying[str(arm)] = number

    def _clear(self, rack, arms):
        lying = self.arms.get(rack, {})
        for arm in arms:
            lying.pop(str(arm), None)
        if not lying:
            self.arms.pop(rack, None)

    def _move(self, number, place, to):
        """What `undo` needs to know of one bundle. A place is None outside the store."""
        bundle = self.bundles[number]
        return {"number": number, "length": bundle["length"], "weight": bundle["weight"], "from": place, "to": to}

    def _note(self, what, *moves):
        self.log.append({"what": what, "moves": list(moves)})
        del self.log[:-UNDO]
