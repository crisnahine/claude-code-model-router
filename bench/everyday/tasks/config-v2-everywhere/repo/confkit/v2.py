"""Config format v2: JSON files, read strictly. docs/config-v2-migration.md says what goes in them.

    cfg = v2.load("tracking", "production")
    timeout = cfg.duration("http.timeout")      # a datetime.timedelta
    cfg.done()                                  # refuses keys that nobody read

A path names nested objects with dots. Every reader takes `optional=True`, which gives None for an absent key.
"""
import datetime as dt
import json
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "config"
FORMAT = 2
UNLIMITED = "unlimited"
UNITS = {"ms": "milliseconds", "s": "seconds", "m": "minutes", "h": "hours", "d": "days"}


class ConfigError(Exception):
    """A config file that can't be used as it is."""


class MissingKey(ConfigError):
    """A key that the job needs isn't in the files."""


class UnknownKey(ConfigError):
    """The files hold a key that the job didn't read."""


class WrongType(ConfigError):
    """A value isn't of the type that the job reads."""


def merge(base, overlay):
    """`overlay` over `base`: objects merge key by key, null removes a key, anything else replaces what was there."""
    result = dict(base)
    for key, value in overlay.items():
        if value is None:
            result.pop(key, None)
        elif isinstance(value, dict):
            result[key] = merge(result[key] if isinstance(result.get(key), dict) else {}, value)
        else:
            result[key] = value
    return result


def expand(value, environ):
    """`${NAME}` from the environment and `$$` for a dollar sign, in every text below `value`."""
    if isinstance(value, dict):
        return {key: expand(item, environ) for key, item in value.items()}
    if isinstance(value, list):
        return [expand(item, environ) for item in value]
    if not isinstance(value, str):
        return value

    def one(match):
        if match.group(0) == "$$":
            return "$"
        name = match.group(1)
        if name is None:
            raise ConfigError(f"a lone $ in {value!r}: write $$ for a dollar sign")
        if name not in environ:
            raise ConfigError(f"the environment has no {name}")
        return environ[name]

    return re.sub(r"\$\$|\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$", one, value)


def _document(path, job):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ConfigError(f"{path}: {error}") from error
    if not isinstance(data, dict) or data.pop("format", None) != FORMAT or data.pop("job", None) != job:
        raise ConfigError(f'{path}: a v2 file is an object with "format": {FORMAT} and "job": "{job}"')
    return data


def _duration(value):
    match = re.fullmatch(r"([0-9]+)(ms|s|m|h|d)", value) if isinstance(value, str) else None
    if not match:
        raise ValueError("a duration is a whole number and one of ms, s, m, h, d")
    return dt.timedelta(**{UNITS[match.group(2)]: int(match.group(1))})


def _decimal(value):
    try:
        number = Decimal(value) if isinstance(value, str) else None
    except InvalidOperation:
        number = None
    if number is None or not number.is_finite():
        raise ValueError("a decimal is a number in quotes")
    return number


def _integer(value):
    if type(value) is not int:
        raise ValueError("a whole number is wanted")
    return value


def _flag(value):
    if type(value) is not bool:
        raise ValueError("true or false is wanted")
    return value


def _text(value):
    if not isinstance(value, str):
        raise ValueError("a text is wanted")
    return value


KINDS = {"text": _text, "integer": _integer, "flag": _flag, "decimal": _decimal, "duration": _duration}


class Config:
    def __init__(self, data, where, read=None, prefix=""):
        self._data = data
        self._where = where
        self._read = set() if read is None else read
        self._prefix = prefix

    def _find(self, path, optional):
        node = self._data
        parts = path.split(".")
        for n, part in enumerate(parts, 1):
            self._read.add(self._prefix + ".".join(parts[:n]))
            if not isinstance(node, dict) or part not in node:
                if optional:
                    return None
                raise MissingKey(f"{self._where}: {self._prefix}{path} is missing")
            node = node[part]
        return node

    def _convert(self, kind, value, path):
        try:
            return KINDS[kind](value)
        except ValueError as error:
            raise WrongType(f"{self._where}: {self._prefix}{path}: {error}, not {value!r}") from None

    def _one(self, kind, path, optional, unlimited=False):
        value = self._find(path, optional)
        if (value is None and optional) or (unlimited and value == UNLIMITED):
            return None
        return self._convert(kind, value, path)

    def text(self, path, optional=False):
        return self._one("text", path, optional)

    def flag(self, path, optional=False):
        return self._one("flag", path, optional)

    def integer(self, path, optional=False, unlimited=False):
        """A whole number. With `unlimited=True` the text "unlimited" is taken too, and gives None."""
        return self._one("integer", path, optional, unlimited)

    def decimal(self, path, optional=False):
        """A decimal.Decimal, from a number in quotes."""
        return self._one("decimal", path, optional)

    def duration(self, path, optional=False, unlimited=False):
        """A datetime.timedelta. With `unlimited=True` the text "unlimited" is taken too, and gives None."""
        return self._one("duration", path, optional, unlimited)

    def texts(self, path, optional=False):
        """A list of texts."""
        value = self._find(path, optional)
        if value is None:
            return None
        if not isinstance(value, list):
            raise WrongType(f"{self._where}: {self._prefix}{path}: a list is wanted, not {value!r}")
        return [self._convert("text", item, path) for item in value]

    def table(self, path, kind, optional=False, unlimited=False):
        """An object whose names are data, such as zones: a dict with the names as the file spells them, each value
        read as `kind`: text, integer, flag, decimal or duration."""
        value = self._find(path, optional)
        if value is None:
            return None
        if not isinstance(value, dict):
            raise WrongType(f"{self._where}: {self._prefix}{path}: an object is wanted, not {value!r}")
        result = {}
        for name, item in value.items():
            self._read.add(f"{self._prefix}{path}.{name}")
            result[name] = None if unlimited and item == UNLIMITED else self._convert(kind, item, f"{path}.{name}")
        return result

    def array(self, path, optional=False):
        """A list of objects: one Config for each, in the order of the file."""
        value = self._find(path, optional)
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
            raise WrongType(f"{self._where}: {self._prefix}{path}: a list of objects is wanted")
        return [Config(item, self._where, self._read, f"{self._prefix}{path}[{n}].") for n, item in enumerate(value)]

    def has(self, path):
        """Whether an object or a key is there. Asking doesn't count as reading it."""
        node = self._data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return False
            node = node[part]
        return True

    def _paths(self, node, prefix):
        if isinstance(node, dict):
            for key, value in node.items():
                yield prefix + key
                yield from self._paths(value, f"{prefix}{key}.")
        elif isinstance(node, list):
            for n, item in enumerate(node):
                yield from self._paths(item, f"{prefix[:-1]}[{n}].")

    def done(self):
        """Call it last: raises UnknownKey when the files hold a key that nobody read."""
        unread = [path for path in self._paths(self._data, self._prefix) if path not in self._read]
        if unread:
            raise UnknownKey(f"{self._where}: nobody reads {', '.join(unread)}")


def load(job, env, root=None, environ=None):
    """The settings of `job` in `env`: base.json, with <env>.json over it where there is one."""
    folder = Path(root or ROOT) / job
    if not (folder / "base.json").exists():
        raise ConfigError(f"{folder / 'base.json'} is missing")
    data = merge({}, _document(folder / "base.json", job))
    if (folder / f"{env}.json").exists():
        data = merge(data, _document(folder / f"{env}.json", job))
    return Config(expand(data, os.environ if environ is None else environ), f"{job} in {env}")
