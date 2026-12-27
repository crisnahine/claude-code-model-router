"""What can go wrong, each with the HTTP status that the API answers with."""


class NoteboxError(Exception):
    status = 500


class Invalid(NoteboxError):
    """The request itself is wrong: a field is missing or has a value that we don't take."""

    status = 400


class Forbidden(NoteboxError):
    """The person may see the notebook but not do this in it."""

    status = 403


class NotFound(NoteboxError):
    """There is no such thing, or the person may not know that there is."""

    status = 404


class Conflict(NoteboxError):
    """It doesn't go with what is there already."""

    status = 409
