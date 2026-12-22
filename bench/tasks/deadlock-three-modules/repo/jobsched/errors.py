"""Exceptions the scheduler and its job handlers raise."""


class Retry(Exception):
    """A handler raises this when the job may succeed if it runs again later."""


class Fatal(Exception):
    """A handler raises this when running the job again can't help; the job goes to the dead letter list."""


class Unknown(KeyError):
    """A queue, job or worker the scheduler has no record of."""
