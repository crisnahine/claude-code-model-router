"""Errors the dispatch code raises."""


class DispatchError(Exception):
    """Base class of every error raised here."""


class Transient(DispatchError):
    """A failure that may go away when the work is tried again."""


class Permanent(Transient):
    """A failure that retrying will not fix."""


class NoDriver(DispatchError):
    """No driver is free for the slot."""


class NotRefundable(DispatchError):
    """The order is not in a state that can be refunded."""
