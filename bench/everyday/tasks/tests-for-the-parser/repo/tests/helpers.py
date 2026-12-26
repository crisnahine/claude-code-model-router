"""What the tests share: cases, messages and mails."""
import datetime

from pigeonhole.case import Case, Message

RULES = {
    "rules": [
        {"mailbox": "repairs", "team": "repairs"},
        {"words": ["leak*", "tap"], "team": "repairs", "tags": ["water"]},
        {"words": ["rent"], "team": "rents", "tags": ["rent"]},
        {"words": ["key", "keys"], "tags": ["keys"]},
    ],
    "urgent_words": ["gas", "locked out"],
}


def at(day, time="09:00"):
    return datetime.datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M")


def message(day, kind="mail", text="Good morning", by="Ada Moss", time="09:00"):
    return Message(at(day, time), kind, by, text)


def case(number="WH-1001", day="2026-03-02", **changes):
    """An open case for the office that nobody has answered, with some fields changed."""
    fields = dict(number=number, subject="A question", sender="Ada Moss", address="ada.moss@mail.example",
                  mailbox="office@wrenfield.example", received=at(day), messages=[message(day)])
    fields.update(changes)
    return Case(**fields)


def mail(subject="Hello", text="Good morning", sender="Ada Moss <Ada.Moss@mail.example>", to="office@wrenfield.example",
         kind="text/plain", **headers):
    """The bytes of a mail. An underscore in the name of a header stands for a hyphen."""
    lines = [f"From: {sender}", f"To: {to}", f"Subject: {subject}", f"Content-Type: {kind}; charset=utf-8"]
    lines += [f"{name.replace('_', '-')}: {value}" for name, value in headers.items()]
    return ("\r\n".join(lines) + "\r\n\r\n" + text).encode("utf-8")
