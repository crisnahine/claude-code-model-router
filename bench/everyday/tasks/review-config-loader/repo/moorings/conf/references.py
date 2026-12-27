"""Fills in ${...}. docs/config/references.md has the rules."""
import re
from pathlib import Path

from moorings.conf.errors import ConfigError
from moorings.conf.secrets import FILE_ENDING, is_secret, secret_from
from moorings.conf.settings import Setting

REFERENCE = re.compile(r"\$(?:\$|\{([^{}]*)\})")
VARIABLE = "env:"


def taken_in(raw):
    """The names of the keys and variables that the references in a text name."""
    names = [match[1].partition(":-")[0] for match in REFERENCE.finditer(raw) if match[1] is not None]
    return [name[len(VARIABLE):] if name.startswith(VARIABLE) else name for name in names]


def fill_in(table, root, variables):
    """The finished settings for a table of raw ones, with the secrets that come from files."""
    return _Filler(table, root, variables).all()


class _Filler:
    def __init__(self, table, root, variables):
        self._table = table
        self._root = Path(root)
        self._variables = variables
        self._done = {}

    def all(self):
        for name in self._table:
            self._setting(name, ())
            if name.endswith(FILE_ENDING) and is_secret(name[:-len(FILE_ENDING)]):
                self._setting(name[:-len(FILE_ENDING)], ())
        return self._done

    def _setting(self, name, within):
        """The finished setting, or None when nothing sets this key. `within` holds the keys that wait for this one."""
        if name in self._done:
            return self._done[name]
        if name in within:
            raise ConfigError("these refer to one another in a circle: " + ", ".join((*within, name)))
        within = (*within, name)
        found = self._table.get(name)
        if found is not None:
            done = Setting(self._filled(name, found.text, within), found.origin, raw=found.text)
        elif is_secret(name) and name + FILE_ENDING in self._table:
            path = self._setting(name + FILE_ENDING, within)
            done = Setting(secret_from(self._root / path.text), path.origin)
        else:
            return None
        self._done[name] = done
        return done

    def _filled(self, name, text, within):
        def value(match):
            if match[1] is None:
                return "$"
            wanted, has_other, other = match[1].partition(":-")
            if wanted.startswith(VARIABLE):
                got = self._variables.get(wanted[len(VARIABLE):])
            else:
                full = wanted if "." in wanted else f"{name.rpartition('.')[0]}.{wanted}"
                setting = self._setting(full, within)
                got = None if setting is None else setting.text
            if got is None and not has_other:
                raise ConfigError(f"{name} refers to {wanted}, which isn't set")
            return other if got is None else got
        return REFERENCE.sub(value, text)
