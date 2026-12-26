"""Settings from relay.json, which the customer's operators write (docs/operators: all times in seconds, `keep_days` in days)."""
import json
from dataclasses import dataclass


@dataclass
class Settings:
    timeout: float = 10
    retry_first: float = 0.5
    retry_most: float = 60
    token_life: float = 900
    keep: float = 30 * 86400
    slow_after: float = 2.5


def load(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    settings = Settings()
    for name in ("timeout", "retry_first", "retry_most", "token_life", "slow_after"):
        if name in raw:
            setattr(settings, name, raw[name])
    if "keep_days" in raw:
        settings.keep = raw["keep_days"] * 86400
    return settings
