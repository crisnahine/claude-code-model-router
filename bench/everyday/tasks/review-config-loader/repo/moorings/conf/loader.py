"""Puts the layers together. docs/config/layers.md has their order."""
import os
from pathlib import Path

from moorings.conf.config import Config
from moorings.conf.files import LayerReader
from moorings.conf.layers import from_caller, from_environment, on_top
from moorings.conf.references import fill_in


def load(service, root="config", environment="production", environ=None, overrides=None, required=()):
    """The configuration of one service. Raises ConfigError, or one of its kinds, when something is wrong with it."""
    root = Path(root)
    overrides = dict(overrides or {})

    def read():
        variables = dict(os.environ if environ is None else environ)
        reader = LayerReader(root)
        layers = [reader.read(root / "base.conf"), reader.read(root / "env" / f"{environment}.conf")]
        for path in (root / "services" / f"{service}.conf", root / "local.conf"):
            if path.exists():
                layers.append(reader.read(path))
        layers.append(from_environment(variables))
        table = on_top(layers)
        settings = fill_in(table, root, variables)
        settings.update(from_caller(overrides))
        return settings

    return Config(read, root, required)
