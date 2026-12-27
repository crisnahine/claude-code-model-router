"""The log of a day: a text file with a line for each entry. docs/log.md says what can be in it."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


class LogError(Exception):
    """An entry isn't as docs/log.md has it."""


@dataclass(frozen=True)
class Kind:
    about: str  # what sort of thing it is about, or None
    values: range = None  # the values it can have, or None if it has none


@dataclass(frozen=True)
class Entry:
    at: datetime
    kind: str
    subject: str  # an id, or None for a kind that isn't about anything
    value: int = None
    note: str = ""


KINDS = {
    "checked": Kind("lift"),
    "fault": Kind("lift"),
    "repaired": Kind("lift"),
    "gust": Kind("gauge", range(0, 100)),
    "opened": Kind("piste"),
    "closed": Kind("piste"),
    "danger": Kind(None, range(1, 6)),
    "blast": Kind("zone"),
    "safe": Kind("zone"),
    "winch": Kind("piste"),
    "winch-off": Kind("piste"),
}


def entry(area, at, words, note=""):
    """An entry from its words, such as ["gust", "ridge", "14"], if it is one that can be."""
    kind = KINDS.get(words[0]) if words else None
    if kind is None:
        raise LogError(f"{' '.join(words[:1]) or 'nothing'!r} is no kind of entry, only {', '.join(KINDS)}")
    form = [words[0], kind.about and kind.about.upper(), "VALUE" if kind.values is not None else None]
    form = [word for word in form if word]
    if len(words) != len(form):
        raise LogError(f"{words[0]} is written `{' '.join(form)}`")
    subject = words[1] if kind.about else None
    if kind.about and subject not in area.named(kind.about):
        raise LogError(f"there is no {kind.about} {subject!r}")
    value = None
    if kind.values is not None:
        if not words[-1].isdecimal() or int(words[-1]) not in kind.values:
            raise LogError(f"{words[-1]!r} isn't between {kind.values[0]} and {kind.values[-1]}")
        value = int(words[-1])
    return Entry(at, words[0], subject, value, note)


class DayLog:
    def __init__(self, folder, area):
        self.folder, self.area = Path(folder) / "log", area

    def _path(self, day):
        return self.folder / f"{day.isoformat()}.log"

    def read(self, day):
        """The entries of a day in order of time; none if there is no file."""
        try:
            lines = self._path(day).read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        found = []
        for number, line in enumerate(lines, 1):
            words, _, note = line.partition(" # ")
            words = words.split()
            if not words:
                continue
            try:
                at = datetime.combine(day, datetime.strptime(words[0], "%H:%M").time())
                found.append(entry(self.area, at, words[1:], note.strip()))
            except ValueError:
                raise LogError(f"{self._path(day).name}, line {number}: {words[0]!r} isn't a time") from None
            except LogError as error:
                raise LogError(f"{self._path(day).name}, line {number}: {error}") from None
        return sorted(found, key=lambda one: one.at)

    def add(self, at, words, note=""):
        new = entry(self.area, at, words, note)
        self.folder.mkdir(parents=True, exist_ok=True)
        with open(self._path(at.date()), "a", encoding="utf-8") as out:
            out.write(f"{at:%H:%M} {' '.join(words)}" + (f"  # {note}" if note else "") + "\n")
        return new
