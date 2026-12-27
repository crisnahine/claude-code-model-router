class TidewayError(Exception):
    """All errors of our own."""


class ConfigError(TidewayError):
    """The configuration can't be used."""


class MessageError(TidewayError):
    """A line that is no message."""


class ServiceError(TidewayError):
    """The weather service didn't take a message."""


class Full(TidewayError):
    """There was no room in the lanes in the time that the caller had."""


class Closed(TidewayError):
    """The lanes take nothing any more."""
