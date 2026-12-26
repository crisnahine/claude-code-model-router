"""One case and what was said in it (docs/cases.md)."""
import datetime
import re
from dataclasses import dataclass, field
from typing import List

STATUSES = ("open", "waiting", "closed")
TEAMS = ("repairs", "rents", "office")
KINDS = ("mail", "reply", "note")
NUMBER = re.compile(r"WH-[0-9]{3,}")
PREFIX = re.compile(r"\s*(re|fw|fwd|aw|wg)\s*:\s*", re.IGNORECASE)
MINUTE = "%Y-%m-%dT%H:%M"


@dataclass
class Message:
    at: datetime.datetime
    kind: str
    by: str
    text: str


@dataclass
class Case:
    number: str
    subject: str
    sender: str
    address: str
    mailbox: str
    received: datetime.datetime
    status: str = "open"
    team: str = "office"
    tags: List[str] = field(default_factory=list)
    messages: List[Message] = field(default_factory=list)

    def first_answer(self):
        """When we answered first, or None."""
        return next((message.at for message in self.messages if message.kind == "reply"), None)

    def waiting_since(self):
        """The first mail that came after our last reply, or None when it's not our turn."""
        since = None
        for message in self.messages:
            if message.kind == "reply":
                since = None
            elif message.kind == "mail" and since is None:
                since = message.at
        return since if self.status == "open" else None

    def closed_on(self):
        """The time of the last message of a closed case, else None."""
        return self.messages[-1].at if self.status == "closed" and self.messages else None


def bare_subject(subject):
    """A subject without Re:, Fwd: and a case number, in one line."""
    subject = re.sub(r"\[WH-[0-9]+\]", " ", subject, flags=re.IGNORECASE)
    while PREFIX.match(subject):
        subject = PREFIX.sub("", subject, count=1)
    return " ".join(subject.split()) or "(no subject)"


def problems(case):
    """What is wrong with a case, for `check`. An empty list when it's fine."""
    found = []
    if not NUMBER.fullmatch(case.number):
        found.append(f"{case.number!r} is no case number")
    if case.status not in STATUSES:
        found.append(f"unknown status {case.status!r}")
    if case.team not in TEAMS:
        found.append(f"unknown team {case.team!r}")
    for tag in case.tags:
        if tag != tag.lower() or re.search(r"[\s,]", tag) or not tag:
            found.append(f"{tag!r} is no tag")
    if [message.at for message in case.messages] != sorted(message.at for message in case.messages):
        found.append("messages aren't in the order of their time")
    found += [f"unknown kind {message.kind!r}" for message in case.messages if message.kind not in KINDS]
    return found


def to_dict(case):
    record = dict(vars(case), received=case.received.strftime(MINUTE))
    record["messages"] = [dict(vars(message), at=message.at.strftime(MINUTE)) for message in case.messages]
    return record


def from_dict(record):
    def minute(text):
        return datetime.datetime.strptime(text, MINUTE)

    messages = [Message(**dict(message, at=minute(message["at"]))) for message in record["messages"]]
    return Case(**dict(record, received=minute(record["received"]), messages=messages))
