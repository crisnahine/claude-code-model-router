"""What can go wrong, each with the exit code that the command line gives it."""


class ShedbookError(Exception):
    exit_code = 1


class DataError(ShedbookError):
    """The books don't allow it: no such item, an item that is out, a row that can't be read."""


class UsageError(ShedbookError):
    """A value on the command line is wrong."""

    exit_code = 2
