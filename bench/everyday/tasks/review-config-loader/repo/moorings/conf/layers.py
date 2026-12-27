"""The layers that are no files, and putting all of them on top of one another. docs/config/layers.md has the order."""
import re

from moorings.conf.errors import ConfigError
from moorings.conf.settings import Setting

PREFIX = "MOORINGS__"
NAME = re.compile(r"[a-z0-9_]+")


def from_environment(variables):
    """MOORINGS__DATABASE__POOL_SIZE=5 sets database.pool_size."""
    table = {}
    for variable, text in sorted(variables.items()):
        if not variable.startswith(PREFIX):
            continue
        names = variable[len(PREFIX):].lower().split("__")
        if len(names) < 2 or not all(NAME.fullmatch(name) for name in names):
            raise ConfigError(f"{variable} doesn't name a section and a key")
        table[".".join(names)] = Setting(text, f"variable {variable}")
    return table


def from_caller(overrides):
    return {name: Setting(text, "override") for name, text in overrides.items()}


def on_top(layers):
    """One table out of all of them. The lowest layer comes first."""
    table = {}
    for layer in layers:
        table.update(layer)
    return table
