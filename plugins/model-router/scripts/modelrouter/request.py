"""The model a person's prompt names."""
from __future__ import annotations

import functools
import re

from .intake import MACHINE_TAG_NAMES
from .registry import Registry

_NEGATION = re.compile(r"(?:\bnot|n't|\bnever|\bwithout|\binstead of|\bavoid|\bno)\s+(?:\w+\s+){0,3}$")


_FOREIGN = rf"(?:{MACHINE_TAG_NAMES}|pasted_content|ide_selection|ide_opened_file)(?![\w-])"
# A tag of pasted text, editor text or Claude Code's own, in code or not; one with no ">" runs to the next "<". Group 1: closing.
_FOREIGN_TAG = re.compile(rf"<(/\s*)?{_FOREIGN}[^<>]*>?", re.I)


# Editor text, from its opening tag to its closing one, or to the prompt's end when it never closes.
@functools.lru_cache(maxsize=None)
def _ide_block() -> re.Pattern:
    return re.compile(r"<ide_(?:selection|opened_file)(?![\w-])[^<>]*>?.*?(?:</ide_(?:selection|opened_file)\s*>|\Z)", re.I | re.S)


# Each runs to its own end or the prompt's, so none backtracks.
_NOT_OWN = [re.compile(p, re.S | re.M) for p in (
    r"(?=[`~])(`{3,}|~{3,}).*?(?:\1|\Z)",
    r"`[^`]*(?:`|\Z)",
    r"^(?: {4}|\t)[^\n]*",
    r"^[ \t]*>[^\n]*",
    r"^[ \t]*/[^\n]*",
    r"[\"\u201c][^\"\u201d]*(?:[\"\u201d]|\Z)",
    r"['\u2018](?<!\w.)[^\n]*?(?:['\u2019](?!\w)|$)",
    r"(?<!\S)\S*[/\\](?:\S*[^\s.!?])?",
)]

# A sentence ends at a question mark, at a full stop or exclamation mark before a space, or at a blank line.
# A run of "." or "!" is tried from its first mark only, so a long run before a letter is read once.
_END = re.compile(r"(?=[?.!\n])(?:\?+|(?<![.!])[.!]+(?=\s|\Z)|\n(?:[ \t\r]*\n)+)")
# Inside a sentence a line break is a space. NUL stands for removed text, so removal never makes a blank line.
_GAP = r"[ \t\r\n\x00]"
# Words that may follow a lifting sentence's model name, after whitespace.
_FOLLOW = ("for", "to", "on", "here", "now", "please", "and", "then", "instead", "at", "with")


def named_model(reg: Registry, prompt: str) -> str | None:
    """A model the user may be asking for: the one their own words ask for ("use opus"), else one ordinary words name, so
    it only prompts Claude to decide."""
    prompt = prompt or ""
    prose = _ide_block().sub(" ", prompt) if "<" in prompt else prompt  # no tag, no editor text; case folding can spell "i" many ways
    return asked_model(reg, prompt) or _find(reg, prose.lower(), "use|using|with|on|via|to")


def asked_model(reg: Registry, prompt: str) -> str | None:
    """The strongest model the person's own words ask for, which lifts the session bound: a sentence that starts with "use"
    and the model's name, after at most one "please", and doesn't end with a question mark. What follows the name is
    limited (see _asks)."""
    names = _names(reg)
    found = _asked(names, prompt or "") if names else ()
    return max(found, key=reg.strength) if found else None


# The prompt hook reads one prompt for the bound and again for its note.
@functools.lru_cache(maxsize=2)
def _asked(names: str, prompt: str) -> tuple[str, ...]:
    asks, found = _asks(names), []
    for text in _own(prompt.replace("\x00", " ")):
        text = text.lower()
        for pattern in _NOT_OWN:
            text = pattern.sub("\x00", text)
        start = 0
        for end in [*_END.finditer(text), None]:
            # endpos makes the sentence's end the end of the text the pattern sees.
            match = asks.match(text, start, end.start() if end else len(text))
            if match and not (end and end.group().startswith("?")):
                found.append(match["model"])
            start = end.end() if end else start
    return tuple(found)


def _own(text: str) -> tuple[str, ...]:
    """The person's own text, as separate texts: what stands before the first tag of Claude Code's own or pasted text,
    whatever its kind, and what stands after the last when it closes a block. Nothing between the two counts, whatever
    it holds, and a backtick run next to a tag, blanks between them or not, goes with it."""
    first = last = None
    for last in _FOREIGN_TAG.finditer(text):
        first = first or last
    if last is None:
        return (text,)
    before = _BEFORE_TAG.sub("", text[:first.start()])
    return (before, _AFTER_TAG.sub("", text[last.end():])) if last[1] is not None else (before,)


_BEFORE_TAG = re.compile(r"`+[ \t]*\Z")
_AFTER_TAG = re.compile(r"\A[ \t]*`+")


@functools.lru_cache(maxsize=8)
def _asks(names: str) -> re.Pattern:
    g = _GAP
    follow = "|".join(_FOLLOW)
    # A version (4.7, 4-7, 5) may follow the name. A "." between digits is no sentence end: _END needs a space.
    return re.compile(
        rf"{g}*(?:please(?:{g}*,)?{g}+)?use{g}+(?:the{g}+)?(?P<model>{names})"
        rf"(?:[ -][0-9]+(?:[.-][0-9]+)?)?"
        rf"(?:{g}+(?:model|agent|agents|subagent|subagents))?"
        rf"(?=,|{g}*\Z|{g}+(?:{follow})(?=,|{g}|\Z))")


def _names(reg: Registry) -> str:
    # A model only a project adds is left out: its name could be any word, and the note would put it on calls.
    return "|".join(re.escape(n) for n, m in reg.models.items() if m.trusted)


def _find(reg: Registry, text: str, verbs: str) -> str | None:
    names = _names(reg)
    if not names:
        return None
    pattern = r"\b(?:%s)\s+(?:the\s+)?(?:claude\s+)?(%s)\b(?!\s*(?:agent|subagent)s?\b)" % (verbs, names)
    for match in re.finditer(pattern, text):
        if not _NEGATION.search(text[max(0, match.start() - 40):match.start()]):
            return match.group(1)
    return None
