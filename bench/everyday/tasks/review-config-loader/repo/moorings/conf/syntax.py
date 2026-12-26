"""Turns the text of one file into statements. Knows nothing of other files. docs/config/files.md has the rules."""
import re
from dataclasses import dataclass, replace

from moorings.conf.errors import ConfigError

BLANKS = " \t"
SECTION = re.compile(r"\[([a-z0-9_]+(?:\.[a-z0-9_]+)*)\]")
INCLUDE = re.compile(r"@include(\?)?[ \t]+(.+)")
KEY = re.compile(r"([a-z0-9_]+)[ \t]*(\+?=)(.*)", re.DOTALL)
QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"(.*)')
ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}


@dataclass(frozen=True)
class Assignment:
    name: str  # with the section, as in booking.hold
    text: str
    adds: bool  # += rather than =
    line: int


@dataclass(frozen=True)
class Include:
    path: str
    optional: bool
    line: int


def parse(text, shown):
    """The statements of a file, in their order. `shown` is the file's name for messages."""
    statements = []
    section = None
    goes_on = False  # whether an indented line belongs to the last statement
    for number, line in enumerate(text.split("\n"), 1):
        bare = line.strip(BLANKS)
        if bare.startswith(("#", ";")):
            continue
        if bare and line[0] in BLANKS:
            if not goes_on:
                raise ConfigError(f"{shown}:{number}: this line is indented, and there is no key above it")
            statements[-1] = _longer(statements[-1], without_comment(line))
            continue
        goes_on = False
        if not bare:
            continue
        if bare.startswith("["):
            match = SECTION.fullmatch(without_comment(bare))
            if not match:
                raise ConfigError(f"{shown}:{number}: a section is written [name] or [name.name]")
            section = match[1]
        elif bare.startswith("@"):
            match = INCLUDE.fullmatch(without_comment(bare))
            if not match:
                raise ConfigError(f"{shown}:{number}: the only word with an @ is @include, with a path")
            statements.append(Include(match[2], match[1] is not None, number))
        else:
            match = KEY.fullmatch(line)
            if not match:
                raise ConfigError(f"{shown}:{number}: neither a section nor key = value")
            if section is None:
                raise ConfigError(f"{shown}:{number}: this key stands before the first section")
            key, sign, rest = match.groups()
            in_quotes = rest.lstrip(BLANKS).startswith('"')
            value = _quoted(rest.strip(BLANKS), f"{shown}:{number}") if in_quotes else without_comment(rest)
            statements.append(Assignment(f"{section}.{key}", value, sign == "+=", number))
            goes_on = not in_quotes
    return statements


def without_comment(text):
    """The text up to its comment, without the blanks at its ends."""
    return text.partition("#")[0].strip(BLANKS)


def _longer(assignment, text):
    return replace(assignment, text=f"{assignment.text}\n{text}" if assignment.text else text)


def _quoted(text, where):
    """The value of a text that starts with a quote, up to the next one."""
    match = QUOTED.fullmatch(text)
    if not match:
        raise ConfigError(f"{where}: the closing quote is missing")
    inside, after = match.groups()
    if without_comment(after):
        raise ConfigError(f"{where}: there is something after the closing quote")

    def escape(found):
        if found[1] not in ESCAPES:
            raise ConfigError(f"{where}: this backslash means nothing, write \\\\ for one")
        return ESCAPES[found[1]]
    return re.sub(r"\\(.)", escape, inside)
