"""The settings of a program. docs/settings.md explains the layers and what a value can be."""
import json
import os
import re
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "config"
VARIABLE = re.compile(r"\$\{(?P<name>\w+)(?::-(?P<default>[^}]*))?\}")


class SettingError(Exception):
    """A setting that isn't there, or has no value here."""


class Settings:
    def __init__(self, tree: dict, variables: dict):
        self._tree = tree
        self._variables = variables

    def get(self, key: str, _asked: tuple = ()):
        """The value of a setting such as "press.spool_photos"."""
        if key in _asked:
            raise SettingError(" -> ".join(_asked + (key,)) + " goes round in a circle")
        own = self._variables.get("INK__" + key.upper().replace(".", "__"))
        if own is not None:
            return _value(own)
        value = self._tree
        for step in key.split("."):
            if not isinstance(value, dict) or step not in value:
                raise SettingError(f"there is no setting {key}")
            value = value[step]
        if not isinstance(value, str):
            return value
        if value.startswith("@"):
            return self.get(value[1:], _asked + (key,))
        variable = VARIABLE.fullmatch(value)
        if not variable:
            return value
        text = self._variables.get(variable["name"], variable["default"])
        if text is None:
            raise SettingError(f"{key} needs the variable {variable['name']}")
        return _value(text)


def load(environment: str = None, variables: dict = None) -> Settings:
    """The settings as they are for a process with these variables, by default this one."""
    variables = dict(os.environ if variables is None else variables)
    environment = environment or variables.get("INK_ENV", "laptop")
    tree = json.loads((FOLDER / "base.json").read_text(encoding="utf-8"))
    extra = FOLDER / f"{environment}.json"
    if extra.exists():
        for section, values in json.loads(extra.read_text(encoding="utf-8")).items():
            tree[section] = {**tree.get(section, {}), **values}
    return Settings(tree, variables)


def _value(text: str):
    """What a variable holds is text. Give numbers back as numbers."""
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text
