"""Reads config/ once, at the start, and checks it."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Tuple

from causeway.errors import ConfigError

FOLDER = Path(__file__).resolve().parent.parent / "config"
PLANS = ("trial", "basic", "starter", "business", "scale", "internal")
GROUPS = ("status", "tiles", "account", "search", "batch", "terrain", "routing", "matrix", "export")


@dataclass(frozen=True)
class Route:
    method: str
    path: str
    group: str
    service: str
    scope: Optional[str]
    cache_seconds: int


@dataclass(frozen=True)
class Key:
    id: str
    token: str
    scopes: FrozenSet[str]
    status: str
    expires: Optional[str]
    replaces: Optional[str]


@dataclass(frozen=True)
class Customer:
    id: str
    name: str
    plan: str
    status: str
    organisation: Optional[str]
    keys: Tuple[Key, ...]


@dataclass(frozen=True)
class Config:
    routes: List[Route]
    customers: Dict[str, Customer]


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path.name}: {error}") from None


def read_routes(path):
    routes = []
    for item in read(path)["routes"]:
        route = Route(item["method"], item["path"], item["group"], item["service"], item.get("scope"),
                      item.get("cache_seconds", 0))
        if route.group not in GROUPS:
            raise ConfigError(f"{route.method} {route.path}: there is no group {route.group!r}")
        if route.cache_seconds and route.method != "GET":
            raise ConfigError(f"{route.method} {route.path}: only GET can be cached")
        routes.append(route)
    return routes


def read_customers(path):
    customers, tokens = {}, set()
    for item in read(path)["customers"]:
        keys = tuple(Key(k["id"], k["token"], frozenset(k["scopes"]), k["status"], k.get("expires"), k.get("replaces"))
                     for k in item["keys"])
        customer = Customer(item["id"], item["name"], item["plan"], item["status"], item.get("organisation"), keys)
        if customer.plan not in PLANS:
            raise ConfigError(f"{customer.id}: there is no plan {customer.plan!r}")
        known = {key.id for key in keys}
        for key in keys:
            if key.token in tokens:
                raise ConfigError(f"{key.id}: its token is already in use")
            if key.replaces is not None and (key.replaces not in known or key.replaces == key.id):
                raise ConfigError(f"{key.id}: replaces {key.replaces!r}, which isn't another key of {customer.id}")
            tokens.add(key.token)
        customers[customer.id] = customer
    return customers


def load(folder=FOLDER):
    folder = Path(folder)
    return Config(read_routes(folder / "routes.json"), read_customers(folder / "customers.json"))
