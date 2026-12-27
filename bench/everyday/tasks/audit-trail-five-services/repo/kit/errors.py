"""The errors that the gateway knows. It shows their text to the caller."""


class Invalid(ValueError):
    """The input can't be used. The gateway answers 400."""


class NotFound(LookupError):
    """There is no such thing. The gateway answers 404."""


class Refused(PermissionError):
    """The caller may not do this, or not now. The gateway answers 403."""
