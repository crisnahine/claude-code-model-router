class PlantError(Exception):
    """What can go wrong for one run without the others noticing."""


class TooMuch(PlantError):
    """More was asked for than the whole pump house gives."""


class OutOfPatience(PlantError):
    """The water and the air didn't come in time."""


class Closed(PlantError):
    """The pump house is closed for this night."""


class ValveError(PlantError):
    """A valve didn't do what it was told."""


class PlanError(ValueError):
    """A plan has a mistake in it."""
