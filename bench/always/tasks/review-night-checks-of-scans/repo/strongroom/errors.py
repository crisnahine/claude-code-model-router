class StoreError(Exception):
    """Something that can't be done, with a text for whoever asked for it."""


class Closed(StoreError):
    """The item is closed to readers."""


class Damaged(StoreError):
    """No good copy could be found."""
