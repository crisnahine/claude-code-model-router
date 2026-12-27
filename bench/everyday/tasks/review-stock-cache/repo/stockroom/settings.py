"""The settings, read from the environment once at the start. docs/operations.md lists them."""
import os
import re
from dataclasses import dataclass
from typing import Tuple

WAREHOUSE = re.compile(r"[A-Z]{3}(-[2-9])?")


class SettingsError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    database: str = "stock.db"
    warehouses: Tuple[str, ...] = ("HAL", "HAL-2", "NOR", "NOR-2", "SHP")
    online_warehouses: Tuple[str, ...] = ("HAL", "HAL-2", "NOR")
    low_stock: int = 10
    low_stock_limit: int = 2
    cache_enabled: bool = True
    cache_ttl_seconds: int = 30
    cache_stale_seconds: int = 300
    cache_max_entries: int = 20000

    def __post_init__(self):
        for code in self.warehouses:
            if not WAREHOUSE.fullmatch(code) or code == "ALL":
                raise SettingsError(f"not a warehouse code: {code!r}")
        strangers = set(self.online_warehouses) - set(self.warehouses)
        if strangers:
            raise SettingsError(f"online but not in the list of warehouses: {', '.join(sorted(strangers))}")
        if self.cache_max_entries < 1:
            raise SettingsError("the cache needs room for one entry at least")


def _codes(text):
    return tuple(code.strip() for code in text.split(",") if code.strip())


def _number(name, text):
    if not re.fullmatch(r"[0-9]+", text):
        raise SettingsError(f"{name} is not a whole number: {text!r}")
    return int(text)


def _switch(name, text):
    if text not in ("0", "1"):
        raise SettingsError(f"{name} is neither 0 nor 1: {text!r}")
    return text == "1"


def from_environment(environ=None):
    environ = os.environ if environ is None else environ
    values = {}

    def take(field, name, convert):
        text = environ.get(name, "").strip()
        if text:
            values[field] = convert(text)

    take("database", "STOCKROOM_DATABASE", str)
    take("warehouses", "STOCKROOM_WAREHOUSES", _codes)
    take("online_warehouses", "STOCKROOM_ONLINE_WAREHOUSES", _codes)
    for field, name in (("low_stock", "STOCKROOM_LOW_STOCK"),
                        ("low_stock_limit", "STOCKROOM_LOW_STOCK_LIMIT"),
                        ("cache_ttl_seconds", "STOCKROOM_CACHE_TTL_SECONDS"),
                        ("cache_stale_seconds", "STOCKROOM_CACHE_STALE_SECONDS"),
                        ("cache_max_entries", "STOCKROOM_CACHE_MAX_ENTRIES")):
        take(field, name, lambda text, name=name: _number(name, text))
    take("cache_enabled", "STOCKROOM_CACHE_ENABLED", lambda text: _switch("STOCKROOM_CACHE_ENABLED", text))
    return Settings(**values)
