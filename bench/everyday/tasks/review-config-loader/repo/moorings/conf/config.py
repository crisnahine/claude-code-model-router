"""What `load` gives to a service. docs/config/in-code.md is its contract."""
import logging
from pathlib import Path

from moorings.conf import values
from moorings.conf.errors import BadValue, MissingKey
from moorings.conf.references import taken_in
from moorings.conf.secrets import is_secret

log = logging.getLogger(__name__)

HIDDEN = "***"
_NONE_GIVEN = object()


class Config:
    def __init__(self, read, root, required=()):
        """`read` reads all layers and gives the finished settings; `reload` calls it again."""
        self._read = read
        self._root = Path(root)
        self._required = tuple(required)
        self._listeners = []
        self._settings = read()
        self._check_required()

    def __contains__(self, name):
        return name in self._settings

    def names(self):
        return sorted(self._settings)

    def section(self, name):
        settings = self._settings
        return {key.rpartition(".")[2]: setting.text for key, setting in settings.items()
                if key.rpartition(".")[0] == name}

    def origin(self, name):
        return self._setting(self._settings, name).origin

    def describe(self):
        """(name, text, origin) for each key, fit to be shown to anybody."""
        return [(name, self._shown(name, setting), setting.origin) for name, setting in sorted(self._settings.items())]

    def _shown(self, name, setting):
        if is_secret(name) or any(is_secret(used) for used in taken_in(setting.raw)):
            return HIDDEN
        return setting.text

    def _setting(self, settings, name):
        if name not in settings:
            raise MissingKey(f"{name} is not set")
        return settings[name]

    # The values, each as the kind that the caller needs

    def get(self, name, default=_NONE_GIVEN):
        return self._value(name, default, str, "a text")

    def get_int(self, name, default=_NONE_GIVEN):
        return self._value(name, default, values.whole_number, "a whole number")

    def get_decimal(self, name, default=_NONE_GIVEN):
        return self._value(name, default, values.decimal_number, "a decimal number")

    def get_bool(self, name, default=_NONE_GIVEN):
        return self._value(name, default, values.yes_or_no, "yes or no")

    def get_duration(self, name, default=_NONE_GIVEN):
        return self._value(name, default, values.duration, "a duration such as 90 or 1h30m")

    def get_size(self, name, default=_NONE_GIVEN):
        return self._value(name, default, values.size, "a size such as 512 or 64k")

    def get_list(self, name, default=_NONE_GIVEN):
        return self._value(name, default, values.entries, "a list")

    def get_path(self, name, default=_NONE_GIVEN):
        return self._value(name, default, self._root.joinpath, "a path")

    def _value(self, name, default, convert, kind):
        settings = self._settings  # once, since another thread can reload
        if name not in settings and default is not _NONE_GIVEN:
            return default
        setting = self._setting(settings, name)
        try:
            return convert(setting.text)
        except ValueError:
            problem = f"{name} ({setting.origin}) is {self._shown(name, setting)!r}, which is not {kind}"
        raise BadValue(problem)

    # Reloading

    def on_change(self, listener):
        """`listener` is called with a set of names after each reload that changed something."""
        self._listeners.append(listener)

    def reload(self):
        old, new = self._settings, self._read()
        changed = {name for name in {*old, *new} if name not in old or name not in new or old[name].text != new[name].text}
        self._settings = new
        self._check_required()
        if changed:
            for listener in tuple(self._listeners):
                try:
                    listener(set(changed))
                except Exception:
                    log.exception("a listener of the configuration failed")
        return changed

    def _check_required(self):
        for name in self._required:
            if name not in self._settings:
                raise MissingKey(f"{name} is required, and nothing sets it")
