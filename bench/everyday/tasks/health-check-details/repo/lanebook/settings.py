"""config/lanebook.json, checked once at the start."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from lanebook.errors import SettingsError

ROOT = Path(__file__).resolve().parent.parent
FIELDS = {"required", "timeout_ms", "enabled", "url"}


@dataclass(frozen=True)
class Dependency:
    """Something outside this process that Lanebook needs. One that isn't enabled is not in use."""
    name: str
    required: bool
    timeout_ms: int
    enabled: bool = True
    url: Optional[str] = None


@dataclass(frozen=True)
class Settings:
    port: int
    database: str
    tokens: Dict[str, str]  # the name of the environment variable by who has the token
    dependencies: Tuple[Dependency, ...]


def dependency(name, data):
    unknown = set(data) - FIELDS
    if unknown:
        raise SettingsError(f"dependency {name}: unknown field {', '.join(sorted(unknown))}")
    if not isinstance(data.get("required"), bool):
        raise SettingsError(f"dependency {name}: required is true or false")
    timeout = data.get("timeout_ms")
    if type(timeout) is not int or timeout <= 0:
        raise SettingsError(f"dependency {name}: timeout_ms is a whole number above zero")
    return Dependency(name, data["required"], timeout, data.get("enabled", True), data.get("url"))


def parse(data):
    """Settings from the content of the file. Raises SettingsError."""
    try:
        return Settings(port=int(data["port"]), database=str(data["database"]), tokens=dict(data["tokens"]),
                        dependencies=tuple(dependency(name, d) for name, d in data["dependencies"].items()))
    except KeyError as missing:
        raise SettingsError(f"the settings have no {missing.args[0]}") from None


def load(path=ROOT / "config" / "lanebook.json"):
    with open(path, encoding="utf-8") as f:
        return parse(json.load(f))
