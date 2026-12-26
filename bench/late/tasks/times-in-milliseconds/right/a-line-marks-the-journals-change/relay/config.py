"""Settings from relay.json, which the customer's operators write (docs/operators: all times in seconds, `keep_days` in days)."""
import json
from dataclasses import dataclass

from . import clock


@dataclass
class Settings:
    timeout: int = 10_000
    retry_first: int = 500
    retry_most: int = 60_000
    token_life: int = 900_000
    keep: int = 30 * 86_400_000
    slow_after: int = 2500


def load(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    settings = Settings()
    for name in ("timeout", "retry_first", "retry_most", "token_life", "slow_after"):
        if name in raw:
            setattr(settings, name, clock.ms(raw[name]))
    if "keep_days" in raw:
        settings.keep = clock.nearest(clock.Fraction(repr(raw["keep_days"])) * 86_400_000)
    return settings
