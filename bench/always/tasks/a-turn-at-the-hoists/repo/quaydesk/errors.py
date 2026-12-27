"""Why a vessel gets no turn. `word` is what its tablet is told."""


class NoTurn(Exception):
    word = "unclear"


class TooHeavy(NoTurn):
    """No hoist on the quay lifts that much."""
    word = "heavy"


class AlreadyThere(NoTurn):
    """The vessel has a turn, or waits for one."""
    word = "already"


class GaveUp(NoTurn):
    """The vessel's patience is over."""
    word = "late"


class Closed(NoTurn):
    """The hoists are closed for today."""
    word = "closed"
