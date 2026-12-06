"""Whether a UserPromptSubmit prompt is the person's own request or a message Claude Code delivered or wrote itself."""
from __future__ import annotations

import re

# Observed engine behavior, not documented.
DELIVERED = "Another Claude session sent a message:"
DELIVERED_TAGS = ("<teammate-message", "<cross-session-message")
PASTED = "<pasted_content"
# Framings Claude Code wraps around turns nobody typed: task notices, command and `!` echoes, hook context. Observed.
MACHINE_TAG_NAMES = r"task-notification|command-[\w-]+|bash-[\w-]+|local-command-[\w-]+|system-reminder"
MACHINE_TAG = re.compile(rf"<(?:{MACHINE_TAG_NAMES})(?![\w-])")
# Only hyphenated tag names count as framing: a person's XML prompt (<task>, <instructions>) has plain names.
# Each element ends at its first closing tag and a name ends where the tag's does, so a failed match never rescans.
ELEMENTS = re.compile(r"(?:\s*<([A-Za-z0-9_]{1,32}(?:-\w{1,32}){1,8})(?![\w-])[^>]*>(?:(?!</\1\s*>).)*</\1\s*>)+\s*", re.S)


def is_delivered(text: object) -> bool:
    """A teammate's report or another session's message, framed as Claude Code delivers it."""
    first, _, rest = (text if isinstance(text, str) else "").lstrip().partition("\n")
    return first.strip() == DELIVERED and rest.lstrip().startswith(DELIVERED_TAGS)


def is_user_prompt(text: object) -> bool:
    """Whether the prompt is the person's own, as opposed to a task notice or another session's message; pasted text and
    a prompt that opens with its own tag count as theirs."""
    text = (text if isinstance(text, str) else "").lstrip()
    if is_delivered(text):
        return False
    return text.startswith(PASTED) or not (MACHINE_TAG.match(text) or ELEMENTS.fullmatch(text))
