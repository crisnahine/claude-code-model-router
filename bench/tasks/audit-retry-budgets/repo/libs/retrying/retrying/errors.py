class TransientError(Exception):
    """A failure that may not happen again: a timeout, a refused connection, a 502, 503 or 504."""


class UpstreamUnavailable(Exception):
    """Every attempt at a call failed."""
