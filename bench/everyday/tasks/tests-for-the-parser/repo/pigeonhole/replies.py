"""The standard replies (docs/replies.md)."""
import re
from pathlib import Path

PLACE = re.compile(r"\{\{\s*(\w+)\s*\}\}")
TEAM_NAMES = {"repairs": "the repairs team", "rents": "the rents team", "office": "the office"}


def names(folder):
    return sorted(path.stem for path in Path(folder).glob("*.txt"))


def long_day(day):
    """Monday 9 November"""
    return f"{day:%A} {day.day} {day:%B}"


def fill(text, case, answer_by):
    """A reply with everything filled in. An unknown name is a ValueError."""
    known = {"first_name": (case.sender.split() or ["neighbour"])[0], "number": case.number, "subject": case.subject,
             "answer_by": long_day(answer_by), "team": TEAM_NAMES[case.team]}

    def value(found):
        if found.group(1) not in known:
            raise ValueError(f"unknown name in a reply: {found.group(1)}")
        return known[found.group(1)]

    return PLACE.sub(value, text)


def draft(folder, name, case, answer_by):
    path = Path(folder) / f"{name}.txt"
    if not path.is_file():
        raise ValueError(f"no reply called {name}; there are {', '.join(names(folder))}")
    return fill(path.read_text(encoding="utf-8"), case, answer_by)
