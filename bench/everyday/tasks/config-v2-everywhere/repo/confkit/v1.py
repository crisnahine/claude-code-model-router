"""Config format v1: INI files. docs/config-v1.md says how they are read."""
import configparser
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "config"
TRUE = {"yes", "true", "on", "1"}
FALSE = {"no", "false", "off", "0"}
_REQUIRED = object()


class ConfigError(Exception):
    """A config file that can't be used as it is."""


def _read(path):
    parser = configparser.RawConfigParser()
    try:
        with open(path, encoding="utf-8") as fh:
            parser.read_file(fh)
    except configparser.Error as error:
        raise ConfigError(f"{path}: {error}") from error
    return {name: dict(parser.items(name)) for name in parser.sections()}


class Config:
    def __init__(self, job, sections, shared, environ):
        self.job = job
        self._sections = sections
        self._shared = shared
        self._environ = environ

    def _resolve(self, value):
        if not value.startswith("env:"):
            return value
        name = value[len("env:"):].strip()
        if name not in self._environ:
            raise ConfigError(f"{self.job}: the environment has no {name}")
        return self._environ[name]

    def text(self, section, key, default=_REQUIRED):
        for source in (self._sections, self._shared):
            if key in source.get(section, {}):
                return self._resolve(source[section][key])
        if default is _REQUIRED:
            raise ConfigError(f"{self.job}: [{section}] {key} is missing")
        return default

    def number(self, section, key, default=_REQUIRED):
        value = self.text(section, key, default)
        try:
            return Decimal(value)
        except InvalidOperation:
            raise ConfigError(f"{self.job}: [{section}] {key} is not a number: {value!r}") from None

    def flag(self, section, key, default=_REQUIRED):
        value = self.text(section, key, default)
        if isinstance(value, bool):
            return value
        if value.lower() in TRUE | FALSE:
            return value.lower() in TRUE
        raise ConfigError(f"{self.job}: [{section}] {key} is neither yes nor no: {value!r}")

    def items(self, section, key, default=_REQUIRED):
        value = self.text(section, key, default)
        return [part.strip() for part in value.split(",") if part.strip()]

    def section(self, name):
        """A whole section as a dict, with the shared defaults for the keys that it lacks."""
        merged = {**self._shared.get(name, {}), **self._sections.get(name, {})}
        return {key: self._resolve(value) for key, value in merged.items()}

    def names(self, prefix):
        """The names of the sections that start with `prefix`, sorted."""
        return sorted(name for name in self._sections if name.startswith(prefix))


def load(job, env, root=None, environ=None):
    root = Path(root or ROOT)
    sections = _read(root / job / "base.ini")
    overlay = root / job / f"{env}.ini"
    if overlay.exists():
        sections.update(_read(overlay))
    shared = root / "defaults.ini"
    return Config(job, sections, _read(shared) if shared.exists() else {}, os.environ if environ is None else environ)
