"""Finds the port that somebody means when they type its name."""
import math
import unicodedata
from dataclasses import dataclass
from typing import Dict, List

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext

NEARBY_KM = 60.0
SYNONYMS = {
    "the hook": "HVN",
    "hook harbour": "HVN",
    "old town pier": "ALD",
    "corran south": "CRS",
    "st brannock": "BRN",
    "saint brannock": "BRN",
}


@dataclass(frozen=True)
class Port:
    code: str
    name: str
    lat: float
    lon: float


def fold(text: str) -> str:
    """Lower case, without accents and double spaces."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(plain.lower().split())


def distance_km(a: Port, b: Port) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def find(ctx: RequestContext, text: str, ports: Dict[str, Port]) -> List[Port]:
    """Ports whose name or code starts with the text, the best match first.

    Spelling mistakes are left to the shop, which has the list of names and shows it while people type. We once tried
    to guess here (search.fuzzy-ports), and it sent people to the wrong island.
    """
    wanted = fold(text)
    if not wanted:
        return []
    if flags.is_on("search.port-synonyms", fallback=True, **ctx.flag_args()) and wanted in SYNONYMS:
        return [ports[SYNONYMS[wanted]]]
    exact = [p for p in ports.values() if p.code.lower() == wanted or fold(p.name) == wanted]
    if exact:
        return exact
    return sorted((p for p in ports.values() if any(w.startswith(wanted) for w in fold(p.name).split())),
                  key=lambda p: p.name)


def nearby(ctx: RequestContext, port: Port, ports: Dict[str, Port]) -> List[Port]:
    """Other ports within an hour's drive, nearest first."""
    if not flags.is_on(flag_keys.NEARBY_PORTS, fallback=True, **ctx.flag_args()):
        return []
    near = [(distance_km(port, other), other) for other in ports.values() if other.code != port.code]
    return [other for km, other in sorted(near, key=lambda pair: pair[0]) if km <= NEARBY_KM]
