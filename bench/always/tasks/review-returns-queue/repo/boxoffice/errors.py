class BoxOfficeError(Exception):
    """A rule says no."""

    status = 409


class Refused(BoxOfficeError):
    """What was asked for isn't possible now."""


class NotFound(BoxOfficeError):
    status = 404


class BadRequest(BoxOfficeError):
    status = 400
