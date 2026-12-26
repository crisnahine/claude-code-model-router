"""What a rule raises when it says no."""


class Refused(Exception):
    """The web layer answers with `status` and the text."""

    status = 400


class BadRequest(Refused):
    status = 400


class Unauthorized(Refused):
    status = 401


class Forbidden(Refused):
    status = 403


class NotFound(Refused):
    status = 404


class Conflict(Refused):
    status = 409


class TooMany(Refused):
    status = 429
