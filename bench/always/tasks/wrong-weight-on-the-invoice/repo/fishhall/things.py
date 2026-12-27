"""What the hall keeps track of. docs/events.md says how each of these comes about and what changes it."""


class Box:
    """A box of fish. `sale` is the number of the sale it went in, or None while nobody has it."""

    def __init__(self, label, vessel, species, grade, weight, day, sale=None):
        self.label = label
        self.vessel = vessel
        self.species = species
        self.grade = grade
        self.weight = weight  # in units of 100 g
        self.day = day  # the day on which it came ashore
        self.sale = sale


class Lot:
    """Boxes that are on a clock together. `left` are those that a buyer can still take, the next one first."""

    def __init__(self, name, boxes):
        self.name = name
        self.boxes = boxes
        self.left = list(boxes)


class Sale:
    """What one press of a button bought: some boxes of a lot at a price in cents per kg."""

    def __init__(self, number, day, lot, buyer, price, boxes):
        self.number = number
        self.day = day
        self.lot = lot
        self.buyer = buyer
        self.price = price
        self.boxes = boxes

    @property
    def weight(self):
        return sum(box.weight for box in self.boxes)


class Account:
    """What we bill together. A buyer who took over another has several numbers. `back` has [day, crates]."""

    def __init__(self, numbers, name, back=()):
        self.numbers = numbers
        self.name = name
        self.back = list(back)
