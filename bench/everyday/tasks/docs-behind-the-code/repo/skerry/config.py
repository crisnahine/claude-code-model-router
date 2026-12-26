"""Read a config file into settings: one value for each option in options.py."""
import configparser
import os

from skerry import cache, fetch, legacy
from skerry.kinds import BadValue
from skerry.options import BY_NAME, OPTIONS


class ConfigError(Exception):
    """All that is wrong with a config file, a line for each fault."""

    def __init__(self, faults):
        super().__init__("\n".join(faults))
        self.faults = list(faults)


def read(text):
    """({name: value} for what the file sets, warnings). Raises ConfigError."""
    parser = configparser.ConfigParser(interpolation=None, strict=True, default_section="\0")
    try:
        parser.read_string(text)
    except configparser.Error as error:
        raise ConfigError([str(error).replace("\n", " ")]) from None
    values, warnings, faults = {}, [], []
    for section in parser.sections():
        for key, raw in parser.items(section):
            written = f"{section}.{key}"
            name, warning = legacy.translate(written)
            if warning:
                warnings.append(warning)
            if name is None:
                continue
            if name not in BY_NAME:
                faults.append(f"{written}: there is no such option")
                continue
            if name in values:
                faults.append(f"{name} is set twice, once under an old name")
                continue
            option = BY_NAME[name]
            if not raw and option.default is None:
                values[name] = None
                continue
            try:
                values[name] = option.kind.read(raw)
            except BadValue as error:
                faults.append(f"{name}: {error}")
    if faults:
        raise ConfigError(faults)
    return values, warnings


def bounds(values):
    """The faults of values that are outside their own option's bounds."""
    for name, value in values.items():
        option = BY_NAME[name]
        if value is None:
            continue
        if option.low is not None and value < option.low:
            yield f"{name}: {option.kind.show(value)} is less than {option.kind.show(option.low)}"
        if option.high is not None and value > option.high:
            yield f"{name}: {option.kind.show(value)} is more than {option.kind.show(option.high)}"


def complete(values):
    """Settings for every option: what the file says, else the default."""
    settings = {option.name: option.default for option in OPTIONS}
    settings.update(values)
    if settings["server.workers"] is None:
        settings["server.workers"] = min(2 * (os.cpu_count() or 1), 32)
    if settings["log.format"] is None:
        settings["log.format"] = "plain"
    if settings["metrics.address"] is None:
        settings["metrics.address"] = settings["server.address"]
    return settings


def load(text):
    """(settings, warnings) for the text of a config file. Raises ConfigError with every fault that it finds."""
    values, warnings = read(text)
    faults = list(bounds(values))
    settings = complete(values)
    faults += cache.check(settings)
    faults += fetch.check(settings)
    if faults:
        raise ConfigError(faults)
    return settings, warnings


def load_file(path):
    with open(path, encoding="utf-8") as file:
        return load(file.read())
