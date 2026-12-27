"""Reads alarms.ini. docs/alarms-format.md says how it is written and which rule holds."""
import configparser
import fnmatch
import re
from collections import namedtuple

MEASURES = ("temperature", "oxygen", "power", "door", "silence")
LEVELS = ("warning", "alarm")
GROUPS = ("office", "duty", "technicians", "tanks")
DEFAULTS = ("for", "tell", "tell off hours", "again")
KEYS = ("rooms", "measure", "level", "above", "below", "off") + DEFAULTS

# `minutes` is `for`, `again` is in minutes or None for never.
Rule = namedtuple("Rule", "name rooms measure level side limit minutes tell tell_off_hours again off")


class FileError(ValueError):
    pass


def minutes(text):
    found = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?", text)
    if not text or not found:
        raise ValueError(f"{text!r} is no time such as 15m, 6h or 6h15m")
    return int(found.group(1) or 0) * 60 + int(found.group(2) or 0)


def groups(text):
    found = tuple(text.split())
    unknown = [group for group in found if group not in GROUPS]
    if unknown or not found:
        raise ValueError(f"there is no group {unknown[0]}" if unknown else "nobody is told")
    return found


def fits(rule, room):
    """Whether a rule is for this room."""
    chosen = [pattern for pattern in rule.rooms if not pattern.startswith("!")]
    left_out = [pattern[1:] for pattern in rule.rooms if pattern.startswith("!")]

    def among(patterns):
        return any(fnmatch.fnmatchcase(room, pattern) for pattern in patterns)

    return among(chosen) and not among(left_out)


def _rule(name, keys, defaults):
    unknown = [key for key in keys if key not in KEYS]
    if unknown:
        raise ValueError(f"there is no key {unknown[0]}")
    for key, choice in (("measure", MEASURES), ("level", LEVELS)):
        if keys.get(key) not in choice:
            raise ValueError(f"{key} is {keys.get(key)}")
    if not keys.get("rooms", "").split():
        raise ValueError("it has no rooms")
    sides = [side for side in ("above", "below") if side in keys]
    if len(sides) != 1:
        raise ValueError("it needs one of above and below")
    if keys.get("off", "no") not in ("yes", "no"):
        raise ValueError(f"off is {keys['off']}")
    values = {**{"for": "0m", "again": "never"}, **defaults, **keys}
    if "tell" not in values:
        raise ValueError("nobody is told")
    return Rule(name, tuple(keys["rooms"].split()), keys["measure"], keys["level"], sides[0], float(keys[sides[0]]), minutes(values["for"]),
                groups(values["tell"]), groups(values.get("tell off hours", values["tell"])),
                None if values["again"] == "never" else minutes(values["again"]), keys.get("off") == "yes")


def parse(text):
    """The rules in the order of the file."""
    parser = configparser.ConfigParser(interpolation=None, default_section="\0")
    try:
        parser.read_string(text)
    except configparser.Error as error:
        raise FileError(str(error).replace("\n", " ")) from None
    defaults, found = {}, []
    if parser.has_section("defaults"):
        defaults = dict(parser["defaults"])
        for key in defaults:
            if key not in DEFAULTS:
                raise FileError(f"[defaults]: there can't be {key}")
    for section in parser.sections():
        if section.startswith("rule "):
            try:
                found.append(_rule(section[5:], dict(parser[section]), defaults))
            except ValueError as error:
                raise FileError(f"[{section}]: {error}") from None
        elif section != "defaults":
            raise FileError(f"[{section}]: nobody knows what this is")
    return found


def read(path):
    with open(path, encoding="utf-8") as file:
        return parse(file.read())


def for_room(rules, room):
    """{(measure, level, side): the rule that holds for this room}"""
    holds = {}
    for rule in rules:
        if fits(rule, room):
            holds[rule.measure, rule.level, rule.side] = rule
    return {key: rule for key, rule in holds.items() if not rule.off}
