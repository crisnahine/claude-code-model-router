"""Which team gets a new case, and with which tags (docs/routing.md)."""
import json
import re
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def has_word(text, words):
    """Whether one of the words is in the text, as a whole word. A `*` at its end stands for any ending."""
    for word in words:
        ending = r"\w*" if word.endswith("*") else r"(?!\w)"
        if re.search(r"(?<!\w)" + re.escape(word.rstrip("*")) + ending, text, re.IGNORECASE):
            return True
    return False


def _fits(rule, mailbox, text):
    if "mailbox" in rule and not mailbox.startswith(rule["mailbox"] + "@"):
        return False
    return "words" not in rule or has_word(text, rule["words"])


def route(rules, mailbox, text):
    """The team and the tags for a mail to this mailbox."""
    team, tags = None, []
    for rule in rules["rules"]:
        if _fits(rule, mailbox, text):
            team = team or rule.get("team")
            tags += [tag for tag in rule.get("tags", []) if tag not in tags]
    return team or "office", tags


def urgent(rules, case):
    """Whether a case belongs at the top of today's list."""
    return any(has_word(f"{case.subject}\n{message.text}", rules["urgent_words"])
               for message in case.messages if message.kind == "mail")
