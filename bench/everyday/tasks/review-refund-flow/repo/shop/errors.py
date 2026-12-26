"""What a rule raises when it says no. The API answers with the error's status and its text."""


class ShopError(Exception):
    status = 400


class BadRequest(ShopError):
    status = 400


class Forbidden(ShopError):
    status = 403


class NotFound(ShopError):
    status = 404


class Conflict(ShopError):
    """What was asked for doesn't fit the state that something is in."""

    status = 409


class NotRefundable(Conflict):
    """The order can't be refunded: not paid, not delivered yet, or delivered too long ago."""


class NothingToRefund(Conflict):
    """No unit is left, or the units asked for aren't."""
