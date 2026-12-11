"""A session's record of its agents' unchecked edits, in `edits.json`: what was written, what was checked or asked
about, and the notes waiting for the main conversation."""
from __future__ import annotations

from typing import Callable, Iterable

from . import store

# A session can be resumed days later with an edit still unchecked, so its record outlives the day a route is kept.
_KEPT = 30 * 24 * 3600
_TOOL_WROTE_KEPT = 100
# A mark is read by the same agent's next hook, seconds later, and a lost one costs only a second scan.
_SCANNED_KEPT = 20
_ASKED_KEPT = 100
# Claude Code cuts a hook's additionalContext at 10,000 characters, and the Stop ask can share it; both kinds of waiting
# line share this.
TELL_CHARS = 6000


class EditRecord:
    """One session's record, read as stored, with junk in any key read as nothing there."""

    def __init__(self, entry: dict):
        self._entry = entry

    @property
    def edited_at(self) -> float:
        """When an agent's newest edit that may be unchecked was made."""
        # An older record marks the session's own edit False; an agent's write clears that mark.
        return 0 if self._entry.get("by_agent") is False else store.stamp(self._entry.get("edited_at"))

    @property
    def checked_or_asked_at(self) -> float:
        """When a check last ran, or the Stop check last asked for one: either settles the edits before it."""
        return store.stamp(self._entry.get("verified_at"))

    def unchecked(self) -> bool:
        """Did an agent edit after the last check or ask?"""
        return self.edited_at > self.checked_or_asked_at

    def agent_work_unwarned(self) -> bool:
        """Did an agent's edit come after the last check or ask and after the early line was last said?"""
        return self.edited_at > max(self.checked_or_asked_at, store.stamp(self._entry.get("early_at")))

    def newest_shell_write(self, heredoc_at: float, file_times: Iterable[float],
                           during_check: Callable[[float], bool]) -> float:
        """When an agent's shell last wrote: its heredoc, or a file changed after the last check or ask and not while
        one of its own checks ran."""
        checked = self.checked_or_asked_at
        return max([heredoc_at, *(at for at in file_times if at > checked and not during_check(at))])

    def tool_writes(self) -> list:
        """The change time and size each file had after a file tool wrote it, for the latest writes; a file still at one
        of these was not changed by a shell."""
        kept = self._entry.get("tool_wrote")
        return [pair for pair in kept if isinstance(pair, list) and len(pair) == 2
                and all(isinstance(n, (int, float)) for n in pair)] if isinstance(kept, list) else []

    def scans(self) -> list:
        """The agents of this session a disk scan has covered: each with when its latest shell call started and what
        the scan found."""
        kept = self._entry.get("scanned")
        return [mark for mark in kept if isinstance(mark, list) and len(mark) == 3
                and isinstance(mark[2], (int, float))] if isinstance(kept, list) else []

    def scan_found(self, agent: object, latest: float) -> float | None:
        """What an earlier hook's scan of this agent's shell calls up to `latest` found, or None when none covers them."""
        return next((mark[2] for mark in self.scans() if mark[:2] == [agent, latest]), None)

    def noted_agents(self) -> list:
        """The agents whose shell's changes were already noted."""
        kept = self._entry.get("asked")
        return [agent for agent in kept if isinstance(agent, str)] if isinstance(kept, list) else []

    def waiting(self) -> list:
        """The notes about agents' shell changes the main conversation has not been told yet."""
        kept = self._entry.get("tell")
        return [note for note in kept if isinstance(note, str)] if isinstance(kept, list) else []

    def switches(self) -> list:
        """The lines about agents that ran outside the user's limits, which the main conversation has not been told yet."""
        kept = self._entry.get("switched")
        return [note for note in kept if isinstance(note, str)] if isinstance(kept, list) else []


def load(session_id: str | None) -> EditRecord:
    """The record as stored, read without the lock."""
    return EditRecord(store.load_entry("edits", session_id))


def _mutate(session_id: str | None, change: Callable[[dict, EditRecord], object]) -> bool:
    """Applies `change` under the lock; True when the write was saved."""
    return store.mutate_entry("edits", session_id, lambda entry: change(entry, EditRecord(entry)), max_age=_KEPT) == "saved"


def newest_that_fit(lines: list, room: int = TELL_CHARS) -> list:
    """The newest of these lines that fit in `room` characters together."""
    kept = []
    for line in reversed(lines):
        room -= len(line)
        if room < 0:
            break
        kept.append(line)
    return kept[::-1]


def _agent_edit(entry: dict, at: float) -> None:
    entry.pop("by_agent", None)
    entry["edited_at"] = at


def note_tool_edit(session_id: str | None, by_agent: bool, wrote: list) -> None:
    # Only an agent's edit waits for a check; the main conversation's write is kept so no shell scan blames an agent.
    def change(entry: dict, record: EditRecord) -> None:
        if by_agent:
            _agent_edit(entry, store.now())
        entry["tool_wrote"] = (record.tool_writes() + wrote)[-_TOOL_WROTE_KEPT:]

    _mutate(session_id, change)


def note_shell_edit(session_id: str | None, wrote: float) -> None:
    # Stamped when the file changed, so a check another agent ran after that still covers it.
    _mutate(session_id, lambda entry, record: _agent_edit(entry, max(wrote, record.edited_at)))


def note_checked_up_to(session_id: str | None, edited: float) -> None:
    """Call when an agent's check or a reviewer's read covered the edits made up to `edited`."""
    _mutate(session_id, lambda entry, record: entry.update(verified_at=max(edited, record.checked_or_asked_at)))


def note_checked_or_asked(session_id: str | None) -> None:
    """Call when the Stop check saw a check run, or asked for one: it settles every edit made before now."""
    at = store.now()  # read before the lock wait, so an edit made during it stays unchecked
    _mutate(session_id, lambda entry, record: entry.update(verified_at=at))


def keep_scan(session_id: str | None, agent: object, covers: float, wrote: float) -> None:
    _mutate(session_id, lambda entry, record: entry.update(scanned=(
        [mark for mark in record.scans() if mark[0] != agent] + [[agent, covers, wrote]])[-_SCANNED_KEPT:]))


def _beside(entry: dict, key: str, lines: list, kept: list) -> None:
    """Leaves under `key` the newest of `lines` that fit beside `kept`, so all the waiting lines fit in `TELL_CHARS`."""
    if lines:
        entry[key] = newest_that_fit(lines, TELL_CHARS - sum(map(len, kept)))


def keep_note(session_id: str | None, agent: str, note: str) -> bool:
    """Keeps a note for the main conversation and the agent as noted, in the room the lines about a switch leave, since
    only they say an agent ran outside the limits while the Stop check still asks about the edit; False when it could
    not be saved."""
    def change(entry: dict, record: EditRecord) -> None:
        entry["asked"] = (record.noted_agents() + [agent])[-_ASKED_KEPT:]
        _beside(entry, "tell", record.waiting() + [note], record.switches())

    return _mutate(session_id, change)


def keep_line(session_id: str | None, note: str) -> bool:
    """Keeps a line for the main conversation about an agent that ran outside the user's limits, apart from the shell
    notes so the verify gate doesn't hold it; False when it could not be saved."""
    def change(entry: dict, record: EditRecord) -> None:
        switched = newest_that_fit([n for n in record.switches() if n != note] + [note])
        entry["switched"] = switched
        _beside(entry, "tell", record.waiting(), switched)

    return _mutate(session_id, change)


def take_notes(session_id: str | None, shell: bool = True) -> str | None:
    """The notes waiting for the main conversation, taken out so each is told once; without `shell` the shell notes
    stay waiting."""
    waiting = load(session_id)
    if not (waiting.switches() or shell and waiting.waiting()):
        return None
    taken: list = []

    def take(entry: dict, record: EditRecord) -> None:
        if shell:
            taken.extend(record.waiting())
            entry.pop("tell", None)
        taken.extend(record.switches())
        entry.pop("switched", None)

    return " ".join(taken) if _mutate(session_id, take) and taken else None


def note_early_line(session_id: str | None, edited: float) -> bool:
    """Marks the early line as said for edits up to now; False when it could not be saved."""
    return _mutate(session_id, lambda entry, record: entry.update(early_at=max(edited, store.now())))
