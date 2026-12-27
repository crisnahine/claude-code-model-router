"""Settings and access rules from config/, for one environment."""
import json
import os
from decimal import Decimal
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"
ENVIRONMENTS = ("development", "staging", "production")
AMOUNTS = ("vat_rate", "deposit_share", "late_fee_per_day")


def _read(name):
    path = CONFIG / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


class Settings:
    def __init__(self, environment, values, access):
        self.environment = environment
        self.access = access
        self._values = {k: Decimal(v) if k in AMOUNTS else v for k, v in values.items()}

    def __getattr__(self, name):
        try:
            return self.__dict__["_values"][name]
        except KeyError:
            raise AttributeError(name) from None


def load(environment=None):
    """The shared files first, then those of the environment, which replace what they repeat."""
    environment = environment or os.environ.get("HIRE_ENV", "development")
    if environment not in ENVIRONMENTS:
        raise ValueError(f"unknown environment {environment!r}")
    values = {**_read("settings.json"), **_read(f"{environment}.json")}
    access = {**_read("access.json"), **_read(f"access.{environment}.json")}
    return Settings(environment, values, access)
