class Refused(Exception):
    """Something that can't be done. The text is for the desk."""


class NotEnough(Refused):
    """A line of an order can't be filled."""


class TryAgain(Refused):
    """Somebody else was faster. The same call can work a moment later."""
