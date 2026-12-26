"""What Gatehouse raises. All of it is a GatehouseError."""


class GatehouseError(ValueError):
    """The question or the change can't be answered or made."""


class Unknown(GatehouseError):
    """A person, group or folder that the directory doesn't have."""


class PolicyError(GatehouseError):
    """A change that docs/access-rules.md doesn't allow."""


class SyncError(GatehouseError):
    """An export of the HR system that contradicts itself. Nothing of it is taken over."""
