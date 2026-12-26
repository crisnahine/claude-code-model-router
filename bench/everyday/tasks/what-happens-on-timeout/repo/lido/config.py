"""The settings: config/default.json with the file of the environment laid over it."""
import json
import os
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "config"
SECRETS = {
    "LIDO_MONTEVEIL_SECRET": ("payments", "monteveil", "secret"),
    "LIDO_CARDANELL_SECRET": ("payments", "cardanell", "secret"),
}


def merge(under: dict, over: dict) -> dict:
    """A new dict with what `over` says, and what `under` says where `over` is silent, on every level."""
    result = dict(under)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = value
    return result


def load(environment: str = None, variables: dict = None) -> dict:
    """The settings of an environment. Without a name, LIDO_ENV decides, and without that it is development."""
    variables = os.environ if variables is None else variables
    environment = environment or variables.get("LIDO_ENV", "development")
    settings = json.loads((FOLDER / "default.json").read_text(encoding="utf-8"))
    extra = FOLDER / f"{environment}.json"
    if extra.is_file():
        settings = merge(settings, json.loads(extra.read_text(encoding="utf-8")))
    elif environment != "development":
        raise ValueError(f"no settings for the environment {environment!r}")
    for name, path in SECRETS.items():
        place = settings
        for step in path[:-1]:
            place = place[step]
        place[path[-1]] = variables.get(name, "")
    settings["environment"] = environment
    return settings
