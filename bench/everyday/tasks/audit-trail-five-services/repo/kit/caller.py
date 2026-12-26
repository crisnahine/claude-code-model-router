"""Who makes a call."""
from dataclasses import dataclass, field
from typing import FrozenSet, Optional


@dataclass(frozen=True)
class Caller:
    """The gateway makes one for each request, from the session or from a service's certificate.

    kind is staff, tenant, contractor or service. acting_for is the id of a tenant: staff can open a tenant's own
    pages to help them on the phone. They then see and change what the tenant could, and their permissions rest.
    """
    kind: str
    id: str
    request_id: str
    permissions: FrozenSet[str] = field(default_factory=frozenset)
    acting_for: Optional[str] = None

    def may(self, permission):
        return self.acting_for is None and permission in self.permissions

    @property
    def tenant_id(self):
        """The tenant whose own things this caller may see, or None."""
        if self.acting_for is not None:
            return self.acting_for
        return self.id if self.kind == "tenant" else None

    def owns(self, tenant_id):
        return self.tenant_id is not None and self.tenant_id == tenant_id
