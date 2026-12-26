"""Who a request is for."""
from dataclasses import dataclass
from typing import Mapping, Optional

TENANTS = {
    "aldermouth": ("Aldermouth Line", "west"),
    "brackwater": ("Brackwater Ferries", "north"),
    "corran": ("Corran & Isles Steam Packet", "isles"),
    "dunskerry": ("Dunskerry Sea Link", "isles"),
    "ferrisay": ("Ferrisay Crossing", "isles"),
    "marrowsound": ("Marrow Sound Shuttle", "west"),
    "northgate": ("Northgate Ro-Ro", "north"),
    "skerrow": ("Skerrow Passenger Boats", "west"),
    "vantry": ("Vantry Harbour Company", "north"),
}


@dataclass(frozen=True)
class RequestContext:
    tenant: str
    region: str
    visitor: str
    locale: str = "en"

    @property
    def tenant_name(self) -> str:
        return TENANTS[self.tenant][0]

    def flag_args(self) -> dict:
        """What the flag client wants to know about a request."""
        return {"tenant": self.tenant, "region": self.region, "visitor": self.visitor}


def from_headers(headers: Mapping[str, str]) -> RequestContext:
    """The context that the gateway put in the headers. An unknown tenant is a KeyError, which the caller turns into
    a 404: a shop that we don't run has no pages."""
    tenant = headers["x-tenant"].strip().lower()
    region: Optional[str] = headers.get("x-region")
    return RequestContext(tenant=tenant, region=region or TENANTS[tenant][1], visitor=headers.get("x-visitor", ""),
                          locale=headers.get("accept-language", "en").split(",")[0].split("-")[0] or "en")
