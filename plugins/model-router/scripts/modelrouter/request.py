"""The model a person's prompt names."""
from __future__ import annotations

import functools
import re

from .intake import MACHINE_TAG_NAMES
from .registry import Registry

_NEGATION = re.compile(r"(?:\bnot|n't|\bnever|\bwithout|\binstead of|\bavoid|\bno)\s+(?:\w+\s+){0,3}$")


_TAGS = rf"</(?P<close>{MACHINE_TAG_NAMES})\s*>|<(?P<open>{MACHINE_TAG_NAMES})(?![\w-])"
_MACHINE_TAG = re.compile(_TAGS, re.I)
# Outside a block, inline code holding one tag alone is the person naming it. Any other code ends before a tag that opens
# a block, so a person's unclosed backtick or fence can't hide where Claude Code's own block starts.
_OPEN = rf"<(?:{MACHINE_TAG_NAMES})(?![\w-])"
_CODE_OR_TAG = re.compile(rf"(`{{3,}}|~{{3,}})(?:(?!{_OPEN}).)*?(?:\1|(?={_OPEN})|\Z)"
                          rf"|` *</?(?:{MACHINE_TAG_NAMES}) *> *`|`(?:(?!{_OPEN})[^`\n])*`|{_TAGS}", re.S | re.I)

# Group 1 or 2 is the id, as written.
_PASTE_ID = r"""\s+(?i:id)\s*=\s*(?:"([^"<>\n]*)"|'([^'<>\n]*)')\s*>"""
_PASTE_OPEN = re.compile(rf"<(?i:pasted_content)(?:{_PASTE_ID}|\b)")
_PASTE_CLOSE = re.compile(rf"</(?i:pasted_content)(?:{_PASTE_ID}|[^<>]*>)")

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
    return asked_model(reg, prompt) or _find(reg, (prompt or "").lower(), "use|using|with|on|via|to")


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
    text = _without_pastes(_without_machine_blocks(prompt.replace("\x00", " "))).lower()
    for pattern in _NOT_OWN:
        text = pattern.sub("\x00", text)
    asks, start, found = _asks(names), 0, []
    for end in [*_END.finditer(text), None]:
        # endpos makes the sentence's end the end of the text the pattern sees.
        match = asks.match(text, start, end.start() if end else len(text))
        if match and not (end and end.group().startswith("?")):
            found.append(match["model"])
        start = end.end() if end else start
    return tuple(found)


def _without_machine_blocks(text: str) -> str:
    """Each block Claude Code wraps in its own tags, at any depth, becomes NUL; an unclosed one runs to the prompt's end.
    Outside a block, a tag in a code span or a fence is text."""
    parts, depth, total, kept_from, at = [], {}, 0, 0, 0
    while True:
        tag = (_MACHINE_TAG if total else _CODE_OR_TAG).search(text, at)
        if not tag:
            break
        at, closing, opening = tag.end(), (tag["close"] or "").lower(), (tag["open"] or "").lower()
        if opening:
            if not total:
                parts.append(text[kept_from:tag.start()])
            depth[opening] = depth.get(opening, 0) + 1
            total += 1
        elif depth.get(closing):
            depth[closing] -= 1
            total -= 1
            if not total:
                parts.append("\x00")
                kept_from = tag.end()
    parts.append("\x00" if total else text[kept_from:])
    return "".join(parts)


def _without_pastes(text: str) -> str:
    """Each pasted block becomes NUL. One whose opening tag has an id ends at the last closing tag with that id, which comes
    after all the pasted text, so nothing pasted can end it early; one with no id ends at its first closing tag."""
    last = {}
    for close in _PASTE_CLOSE.finditer(text):
        if _id(close) is not None:
            last[_id(close)] = close.end()
    parts, at = [], 0
    while True:
        opening = _PASTE_OPEN.search(text, at)
        if not opening:
            break
        parts.append(text[at:opening.start()] + "\x00")
        if _id(opening) is None:
            close = _PASTE_CLOSE.search(text, opening.end())
            at = close.end() if close else len(text)
        else:
            end = last.get(_id(opening), 0)
            at = end if end > opening.end() else len(text)
    parts.append(text[at:])
    return "".join(parts)


def _id(tag: re.Match) -> str | None:
    return tag[1] if tag[1] is not None else tag[2]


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
