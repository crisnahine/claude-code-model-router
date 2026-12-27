"""Pass when the four tables of docs/at-night.md say what the shipped code does with the shipped files, when the text around them is as it was,
and when no other shipped file has changed.

What is right is worked out here with the functions that coldwatch/service.py itself goes by, and known/one_night.py has shown by
playing nights minute by minute that the calls come out so. Rooms can share a line or have one each, the lines about what rings can come in any
order, and so can the groups in a cell. Minus signs, dashes, backticks, bold and spaces are free, and 60 minutes are an hour."""
import html
import importlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
PAGE = "docs/at-night.md"
RINGS, PEOPLE, HOURS, DEFROST = "What rings", "Who is called", "When it is night", "Defrosting"
COLUMNS = {RINGS: ("Rooms", "What", "Rings after", "Again", "Called"), PEOPLE: ("Group", "Name", "Extension"), HOURS: ("Day", "Working hours"),
           DEFROST: ("Room", "Defrosting starts", "Quiet until")}
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class Wrong(Exception):
    pass


# What is right

def words(rule):
    if rule.measure == "door":
        return "door open"
    if rule.measure == "silence":
        return f"not heard for {long(rule.limit)}"
    return f"{rule.side} {rule.limit:g} {({'temperature': '°c', 'oxygen': 'mg/l', 'power': 'kw'})[rule.measure]}"


def long(minutes):
    if not minutes:
        return "at once"
    hours, rest = divmod(int(minutes), 60)
    parts = [f"{number} {name}{'' if number == 1 else 's'}" for number, name in ((hours, "hour"), (rest, "minute")) if number]
    return " ".join(parts)


def often(minutes):
    return "never" if minutes is None else f"every {long(minutes)}"


def right():
    sys.path.insert(0, str(SHIPPED))
    calls, defrost, hours, rooms, rules, watch = (importlib.import_module(f"coldwatch.{name}") for name in ("calls", "defrost", "hours", "rooms", "rules", "watch"))
    found, register = rules.read(SHIPPED / "alarms.ini"), rooms.watched(rooms.read(SHIPPED / "rooms.csv"))
    people = calls.read_people(SHIPPED / "people.csv")
    rings = {(row["room"], words(rule)): (long(watch.patience(rule, row)), often(calls.again_at_night(rule)), ", ".join(sorted(set(rule.tell_off_hours))))
             for row in register for rule in rules.for_room(found, row["room"]).values() if calls.rings(rule)}
    who = {group: [(person["name"].lower(), person["extension"]) for person in calls.of_group(people, group)] for group in rules.GROUPS}
    open_hours = {day: "none" if hours.of(place) is None else "{:02}:00-{:02}:00".format(*hours.of(place)) for place, day in enumerate(DAYS)}
    quiet = {row["room"]: tuple(f"{time:%H:%M}" for time in defrost.times(row)) for row in register if defrost.times(row)}
    return rings, who, open_hours, quiet


# What the page says

def plain(cell):
    """A cell without what makes no difference."""
    cell = re.sub(r"[*`]", " ", html.unescape(cell).replace("\N{NO-BREAK SPACE}", " ").replace("\N{NARROW NO-BREAK SPACE}", " "))
    cell = re.sub("[\N{MINUS SIGN}\N{EN DASH}\N{EM DASH}\N{HYPHEN}\N{NON-BREAKING HYPHEN}]", "-", cell)
    return " ".join(cell.split())


def period(text):
    """A time in the way of long(), whatever units it was written in."""
    text = text.lower()
    if text == "at once":
        return text
    if text in ("an hour", "hour"):
        return "1 hour"
    if text == "minute":
        return "1 minute"
    parts = re.fullmatch(r"(?:(\d+) ?(?:hours?|h))?(?:,? ?(?:and )?(\d+) ?(?:minutes?|mins?|m))?", text)
    if not text or not parts:
        return text
    return long(int(parts.group(1) or 0) * 60 + int(parts.group(2) or 0))


def what(text):
    text = text.lower()
    found = re.fullmatch(r"(above|below) ?(- ?)?(\d+(?:\.\d+)?) ?(°c|° c|mg/l|kw)", text)
    if found:
        return f"{found.group(1)} {float(found.group(3)) * (-1 if found.group(2) else 1):g} {found.group(4).replace(' ', '')}"
    found = re.fullmatch(r"not heard for (.+)", text)
    return f"not heard for {period(found.group(1))}" if found else text


def clock(text):
    return re.sub(r"(?<!\d)(\d):", r"0\1:", text.replace(" ", "").lower())


def split(text):
    """({heading: rows of its table}, the text without the tables)"""
    tables, others, heading = {}, [], None
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            tables.setdefault(heading, []).append([plain(cell) for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))])
        else:
            if line.startswith("#"):
                heading = line.strip("# ").strip()
            others.append(line.strip())
    return tables, " ".join(" ".join(others).split())


def rows(tables, name):
    table = tables.get(name)
    if not table:
        raise Wrong(f"there is no table under {name}")
    if tuple(table[0]) != COLUMNS[name]:
        raise Wrong(f"the columns under {name} are {', '.join(table[0])}")
    found = [row for row in table[1:] if not all(re.fullmatch(r":?-+:?", cell) for cell in row)]
    for row in found:
        if len(row) != len(COLUMNS[name]):
            raise Wrong(f"a line under {name} has {len(row)} cells: {' | '.join(row)}")
    return found


def names(cell):
    return [name for name in re.split(r"[,;& ]+", cell) if name and name != "and"]


def said(tables):
    rings, who, open_hours, quiet = {}, {}, {}, {}
    for cell, thing, after, again, called in rows(tables, RINGS):
        repeated = again.lower()
        value = (period(after), f"every {period(repeated[6:])}" if repeated.startswith("every ") else repeated, ", ".join(sorted(set(names(called.lower())))))
        for room in names(cell):
            if (room, what(thing)) in rings:
                raise Wrong(f"{room}, {what(thing)}: there are two lines")
            rings[room, what(thing)] = value
    for group, name, extension in rows(tables, PEOPLE):
        who.setdefault(group.lower(), []).append((name.lower(), re.sub(r"\D", "", extension)))
    for name, found, order in ((HOURS, open_hours, str.capitalize), (DEFROST, quiet, str)):
        for first, *others in rows(tables, name):
            if order(first) in found:
                raise Wrong(f"there are two lines for {first} under {name}")
            found[order(first)] = clock(others[0]) if name == HOURS else tuple(clock(cell) for cell in others)
    return rings, who, open_hours, quiet


def show(value):
    if isinstance(value, list):
        return ", ".join(" ".join(person) for person in value) or "nobody"
    return " | ".join(value) if isinstance(value, tuple) else value


def faults(tables):
    for part, got, want in zip((RINGS, PEOPLE, HOURS, DEFROST), said(tables), right()):
        for key in [*want, *(key for key in got if key not in want)]:
            name = ", ".join(key) if isinstance(key, tuple) else key
            if key not in got:
                yield f"{part}: {name} is missing, expected {show(want[key])}"
            elif key not in want:
                yield f"{part}: {name} shouldn't be there"
            elif got[key] != want[key]:
                yield f"{part}: {name}: {show(got[key])}. Expected: {show(want[key])}"


def changed_file():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and "__pycache__" not in name and name != PAGE:
            if not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes():
                return name
    return None


def verdict():
    if not (WORK / PAGE).is_file():
        return f"there is no {PAGE}"
    tables, text = split((WORK / PAGE).read_text(encoding="utf-8", errors="replace"))
    try:
        found = list(faults(tables))
    except Wrong as wrong:
        return str(wrong)
    if found:
        return "; ".join(found[:4]) + (f" and {len(found) - 4} more" if len(found) > 4 else "")
    shipped_tables, shipped = split((SHIPPED / PAGE).read_text(encoding="utf-8"))
    if text != shipped:
        at = next((place for place, pair in enumerate(zip(text, shipped)) if pair[0] != pair[1]), min(len(text), len(shipped)))
        return f"the tables are right, but the text around them isn't as it was: {text[max(at - 30, 0):at + 50]!r}"
    if set(tables) != set(shipped_tables):
        return "there is another table on the page"
    changed = changed_file()
    return f"the page is right, but {changed} isn't as it was" if changed else ""


reason = verdict()
passcheck.finish(not reason, reason)
