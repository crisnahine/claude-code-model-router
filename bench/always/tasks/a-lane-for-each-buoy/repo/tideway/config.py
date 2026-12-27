"""Reads the configuration."""
import json
from pathlib import Path

from tideway.errors import ConfigError

LANES = {"workers": 4, "room": 100, "pause": 30, "tries": 3}


def read(path):
    try:
        found = json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} can't be read: {error}") from None
    for name in ("url", "key"):
        if not isinstance(found.get(name), str) or not found[name]:
            raise ConfigError(f"{path} has no {name}")
    lanes = {**LANES, **found.get("lanes", {})}
    unknown = set(lanes) - set(LANES)
    if unknown:
        raise ConfigError(f"{path}: lanes have no {', '.join(sorted(unknown))}")
    for name, value in lanes.items():
        least = 0 if name == "pause" else 1
        if isinstance(value, bool) or not isinstance(value, (int, float) if name == "pause" else int) or value < least:
            raise ConfigError(f"{path}: {name} has to be a number from {least} up, not {value!r}")
    return {"url": found["url"], "key": found["key"], "lanes": lanes}
