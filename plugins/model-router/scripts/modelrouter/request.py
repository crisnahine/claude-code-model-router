"""The model a person's prompt names."""
from __future__ import annotations

import functools
import re

from .registry import Registry

_NEGATION = re.compile(r"(?:\bnot|n't|\bnever|\bwithout|\binstead of|\bavoid|\bno)\s+(?:\w+\s+){0,3}$")


# Not the person's own words: pasted text, code, quotes, URLs, paths. Each runs to its end or the prompt's, so none backtracks.
_NOT_OWN = [re.compile(p, re.S | re.M) for p in (
    r"<pasted_content\b.*?(?:</pasted_content[^>]*>|\Z)",
    r"(?=[`~])(`{3,}|~{3,}).*?(?:\1|\Z)",
    r"`[^`]*(?:`|\Z)",
    r"^(?: {4}|\t)[^\n]*",
    r"^[ \t]*>[^\n]*",
    r"[\"\u201c][^\"\u201d]*(?:[\"\u201d]|\Z)",
    r"['\u2018](?<!\w.)[^\n]*?(?:['\u2019](?!\w)|$)",
    r"(?<!\S)\S*[/\\]\S*",
)]

_NEGATIONS = ("not|no|never|nobody|none|nothing|neither|nor|without|avoid|avoiding|stop|stopped|quit|dont|wont|cant"
              r"|shouldnt|instead\s+of|rather\s+than")


def named_model(reg: Registry, prompt: str) -> str | None:
    """A model the user may be asking for ("use opus"); ordinary words too, so it only prompts Claude to decide."""
    return _find(reg, (prompt or "").lower(), "use|using|with|on|via|to")


def asked_model(reg: Registry, prompt: str) -> str | None:
    """A model the person's own words ask for, as "use opus" or "using opus" with no negation before it in its
    sentence, which lifts the session bound."""
    names = _names(reg)
    if not names:
        return None
    text = (prompt or "").lower()
    for pattern in _NOT_OWN:
        text = pattern.sub(" ", text)
    negated = False
    for token in _scanner(names).finditer(text):
        if token["verb"]:
            if token["model"] and not negated:
                return token["model"]
            negated = False
        elif not token["hedge"]:
            negated = not token["end"]
    return None


@functools.lru_cache(maxsize=8)
def _scanner(names: str) -> re.Pattern:
    """A sentence end clears a negation, and a negation holds the next "use" or "using" in its sentence."""
    # The lookahead and backreference take a run of spaces whole: Python 3.9 has no possessive quantifier.
    model = r"(?:(?=(?P<gap>\s+))(?P=gap)(?:the\s+)?(?:claude\s+)?(?P<model>%s)\b(?!\.\w)(?!\s*(?:agent|subagent)s?\b))?"
    return re.compile(r"(?P<end>[.!?](?=\s|\Z)|\n[ \t]*\n)|n['\u2019]t\b|(?<![a-z])(?:(?P<hedge>not\s+(?:sure|certain))"
                      r"|%s|(?P<verb>use|using))\b" % _NEGATIONS + model % names)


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
