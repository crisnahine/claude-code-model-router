"""The configuration loader up to release 1.x. moorings.conf has taken its place."""
import decimal
import logging
import os
import re
from pathlib import Path

log = logging.getLogger(__name__)

PREFIX = "MOORINGS__"
SECRET_WORDS = ("password", "secret", "token", "apikey")
HIDDEN = "***"
_NOTHING = object()

_SECTION = re.compile(r"\[([a-z0-9_]+(?:\.[a-z0-9_]+)*)\]$")
_KEY = re.compile(r"([a-z0-9_]+)[ \t]*(\+=|=|:)(.*)$", re.S)
_INCLUDE = re.compile(r"@include(\?)?[ \t]+(.+)$")
_REFERENCE = re.compile(r"\$(?:\$|\{([^{}]*)\})")
_DURATION = re.compile(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m(?!s))?(?:(\d+)s)?(?:(\d+)ms)?$", re.A)
_ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}
_BOOLS = {"yes": True, "true": True, "on": True, "1": True, "y": True,
          "no": False, "false": False, "off": False, "0": False, "n": False}
_texts = {}  # path -> (time of the last change, size, text)


class ConfigError(Exception):
    pass


class MissingKey(ConfigError, KeyError):
    def __str__(self):
        return str(self.args[0])


class BadValue(ConfigError, ValueError):
    pass


class FileProblem(ConfigError, OSError):
    pass


def _is_secret(name):
    last = name.rsplit(".", 1)[-1].lower()
    return any(word in last for word in SECRET_WORDS)


def _read_text(path):
    try:
        stat = os.stat(str(path))
        known = _texts.get(str(path))
        if known and known[:2] == (stat.st_mtime_ns, stat.st_size):
            return known[2]
        with open(str(path), encoding="utf-8-sig", newline="") as fh:
            text = fh.read().replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as e:
        raise FileProblem("can't read %s: %s" % (path, e))
    _texts[str(path)] = (stat.st_mtime_ns, stat.st_size, text)
    return text


class Loader(object):
    """Holds the table while the layers go into it, one after another. An entry is [text, origin]."""

    def __init__(self, root, environ):
        self.root = Path(root)
        self.environ = environ
        self.table = {}

    def shown(self, path):
        try:
            return Path(os.path.relpath(str(path), str(self.root))).as_posix()
        except ValueError:
            return str(path)

    def put(self, name, text, origin, add=False):
        if add and name in self.table:
            if not text:
                return
            if self.table[name][0]:
                text = self.table[name][0] + "\n" + text
        self.table[name] = [text, origin]

    def read_file(self, path, above=()):
        real = os.path.realpath(str(path))
        if real in above:
            raise ConfigError("%s includes itself" % self.shown(path))
        text = _read_text(path)
        section = None
        last = None  # the key that an indented line goes on with, and where it stands
        for n, line in enumerate(text.split("\n"), 1):
            where = "%s:%d" % (self.shown(path), n)
            stripped = line.strip(" \t")
            if not stripped:
                last = None
                continue
            if stripped[0] in "#;":
                continue
            if line[0] in " \t":
                if last is None:
                    raise ConfigError("%s: an indented line without a key above it" % where)
                self.put(last[0], self.plain(line), last[1], add=True)
                continue
            last = None
            if stripped[0] == "[":
                m = _SECTION.match(self.plain(stripped))
                if not m:
                    raise ConfigError("%s: not a section" % where)
                section = m.group(1)
                continue
            m = _INCLUDE.match(self.plain(stripped))
            if m:
                other = Path(path).parent / m.group(2)
                if m.group(1) and not other.exists():
                    continue
                self.read_file(other, above + (real,))
                continue
            m = _KEY.match(line)
            if not m:
                raise ConfigError("%s: neither a section nor a key" % where)
            if section is None:
                raise ConfigError("%s: a key before the first section" % where)
            name = "%s.%s" % (section, m.group(1))
            rest = m.group(3)
            if rest.lstrip(" \t").startswith('"'):
                self.put(name, self.quoted(rest.strip(" \t"), where), where, add=m.group(2) == "+=")
            else:
                self.put(name, self.plain(rest), where, add=m.group(2) == "+=")
                last = (name, where)

    def plain(self, text):
        """Without the comment and the blanks around it. A # is a comment only after a blank."""
        m = re.search(r"[ \t]#", text)
        if m:
            text = text[:m.start()]
        return text.strip(" \t")

    def quoted(self, text, where):
        out = []
        i = 1
        while i < len(text) and text[i] != '"':
            if text[i] == "\\":
                i += 1
                if text[i:i + 1] not in _ESCAPES:
                    raise ConfigError("%s: an unknown escape" % where)
                out.append(_ESCAPES[text[i]])
            else:
                out.append(text[i])
            i += 1
        if i >= len(text):
            raise ConfigError("%s: no closing quote" % where)
        if self.plain(text[i + 1:]):
            raise ConfigError("%s: something after the closing quote" % where)
        return "".join(out)

    def read_environ(self):
        for variable in sorted(self.environ):
            if not variable.startswith(PREFIX):
                continue
            parts = variable[len(PREFIX):].lower().split("__")
            if len(parts) < 2 or not all(re.match(r"[a-z0-9_]+$", p) for p in parts):
                raise ConfigError("%s names no key" % variable)
            self.put(".".join(parts), self.environ[variable], "variable %s" % variable)

    def fill_in(self):
        """The finished settings: name -> (text, origin, whether there is a secret in it)."""
        done = {}
        for name in list(self.table):
            self.value(name, done, ())
            if name.endswith("_file") and _is_secret(name[:-5]):
                self.value(name[:-5], done, ())
        return done

    def value(self, name, done, above):
        """Fills in one key and all that it takes in. None when it isn't set."""
        if name in done:
            return done[name]
        if name in above:
            raise ConfigError("a circle of references: %s" % " -> ".join(above + (name,)))
        if name in self.table:
            text, origin = self.table[name]
            text, secret = self.expand(text, name, done, above + (name,))
            done[name] = (text, origin, secret or _is_secret(name))
        elif _is_secret(name) and name + "_file" in self.table:
            path, origin, _ = self.value(name + "_file", done, above + (name,))
            done[name] = (self.secret_file(path), origin, True)
        else:
            return None
        return done[name]

    def expand(self, text, name, done, above):
        found = []

        def replace(m):
            if m.group(0) == "$$":
                return "$"
            wanted, colon, other = m.group(1).partition(":-")
            if wanted.startswith("env:"):
                value = self.environ.get(wanted[4:])
                found.append(_is_secret(wanted[4:]))
            else:
                if "." not in wanted:
                    wanted = "%s.%s" % (name.rsplit(".", 1)[0], wanted)
                entry = self.value(wanted, done, above)
                value = entry[0] if entry else None
                found.append(entry[2] if entry else _is_secret(wanted))
            if value is None:
                if not colon:
                    raise ConfigError("%s refers to %s, which is not set" % (name, wanted))
                return other
            return value
        return _REFERENCE.sub(replace, text), any(found)

    def secret_file(self, path):
        path = self.root / path
        try:
            with open(str(path), encoding="utf-8", newline="") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            raise FileProblem("can't read %s: %s" % (path, e))
        if text.endswith("\r\n"):
            return text[:-2]
        return text[:-1] if text.endswith("\n") else text


class Config(object):
    def __init__(self, read, root):
        self._read = read
        self._root = Path(root)
        self._listeners = []
        self._settings = read()

    # Asking

    def __contains__(self, name):
        return name in self._settings

    def names(self):
        return list(self._settings)

    def section(self, name):
        start = name + "."
        return dict((key[len(start):], entry[0]) for key, entry in self._settings.items()
                    if key.startswith(start) and "." not in key[len(start):])

    def origin(self, name):
        return self._entry(self._settings, name)[1]

    def describe(self):
        return [(name, HIDDEN if secret else text, origin) for name, (text, origin, secret) in self._settings.items()]

    def _entry(self, settings, name):
        if name not in settings:
            raise MissingKey("%s is not set" % name)
        return settings[name]

    # Values

    def _get(self, name, default, convert, kind):
        settings = self._settings
        if name not in settings and default is not _NOTHING:
            return default
        text, origin, secret = self._entry(settings, name)
        try:
            return convert(text)
        except (ValueError, ArithmeticError):
            pass
        raise BadValue("%s (%s) is not %s: %s" % (name, origin, kind, HIDDEN if secret else repr(text)))

    def get(self, name, default=_NOTHING):
        return self._get(name, default, str, "a text")

    def get_int(self, name, default=_NOTHING):
        def convert(text):
            if not re.match(r"[+-]?[0-9]+(_[0-9]+)*\Z", text):
                raise ValueError
            return int(text)
        return self._get(name, default, convert, "a whole number")

    def get_decimal(self, name, default=_NOTHING):
        def convert(text):
            if not re.match(r"[+-]?[0-9]+(\.[0-9]+)?\Z", text):
                raise ValueError
            return decimal.Decimal(text)
        return self._get(name, default, convert, "a decimal number")

    def get_bool(self, name, default=_NOTHING):
        def convert(text):
            if text.lower() not in _BOOLS:
                raise ValueError
            return _BOOLS[text.lower()]
        return self._get(name, default, convert, "yes or no")

    def get_duration(self, name, default=_NOTHING):
        def convert(text):
            if re.match(r"[0-9]+\Z", text):
                return float(text)
            m = _DURATION.match(text)
            if not m or not text or text != m.group(0):
                raise ValueError
            d, h, mi, s, ms = [int(g or 0) for g in m.groups()]
            return ((d * 24 + h) * 60 + mi) * 60 + s + ms / 1000.0
        return self._get(name, default, convert, "a duration")

    def get_size(self, name, default=_NOTHING):
        def convert(text):
            m = re.match(r"([0-9]+)([kmg]?)\Z", text.lower())
            if not m:
                raise ValueError
            return int(m.group(1)) * 1024 ** " kmg".index(m.group(2) or " ")
        return self._get(name, default, convert, "a size")

    def get_list(self, name, default=_NOTHING):
        return self._get(name, default, lambda text: [e.strip() for e in re.split(r"[,\n]", text) if e.strip()], "a list")

    def get_path(self, name, default=_NOTHING):
        return self._get(name, default, lambda text: self._root / text, "a path")

    # Reloading

    def on_change(self, listener):
        self._listeners.append(listener)

    def reload(self):
        new = self._read()
        old = self._settings
        changed = set(n for n in set(old) | set(new) if n not in old or n not in new or old[n][0] != new[n][0])
        self._settings = new
        if changed:
            for listener in list(self._listeners):
                try:
                    listener(set(changed))
                except Exception:
                    log.exception("a listener of the configuration failed")
        return changed


def load(service, root="config", environment="production", environ=None, overrides=None, required=()):
    overrides = dict(overrides or {})
    required = tuple(required)

    def read():
        loader = Loader(root, dict(os.environ if environ is None else environ))
        loader.read_file(loader.root / "base.conf")
        loader.read_file(loader.root / "env" / (environment + ".conf"))
        for path in (loader.root / "services" / (service + ".conf"), loader.root / "local.conf"):
            if path.exists():
                loader.read_file(path)
        loader.read_environ()
        for name, text in overrides.items():
            loader.put(name, text, "override")
        settings = loader.fill_in()
        for name in required:
            if name not in settings:
                raise MissingKey("%s is required and not set" % name)
        return settings

    return Config(read, root)
