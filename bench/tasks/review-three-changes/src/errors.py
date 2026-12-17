"""Errors the handlers turn into HTTP answers."""


class Refused(Exception):
    """The request can't be done as asked; `status` is the HTTP code and `message` is shown to the caller."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class SupplierDown(Exception):
    """The supplier's service did not answer."""
