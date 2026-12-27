"""Writes the texts and mails that tell people about their parcel, and says when and how to send them."""
import datetime as dt
from string import Template

from confkit import v1


def _clock(text):
    hours, minutes = text.split(":")
    return dt.time(int(hours), int(minutes))


class Notices:
    def __init__(self, cfg):
        self._timeout = int(cfg.number("http", "timeout"))
        self._user_agent = cfg.text("http", "user-agent")
        self._mail = {"host": cfg.text("mail", "host"), "port": int(cfg.number("mail", "port")),
                      "sender": cfg.text("mail", "from"), "password": cfg.text("mail", "password")}
        self._sms = None
        if cfg.flag("sms", "enabled", False):
            self._sms = {"sender": cfg.text("sms", "sender"), "token": cfg.text("sms", "token"),
                         "longest": int(cfg.number("sms", "max-length", 160))}
        self._attempts = int(cfg.number("retry", "attempts", 3))
        self._backoff = int(cfg.number("retry", "backoff"))
        self._factor = int(cfg.number("retry", "factor", 2))
        self._ceiling = int(cfg.number("retry", "ceiling", 0))
        self._quiet = None
        if cfg.flag("quiet", "enabled", False):
            self._quiet = (_clock(cfg.text("quiet", "from")), _clock(cfg.text("quiet", "until")))
        self._subjects = cfg.section("subjects")
        self._templates = cfg.section("templates")

    def text(self, kind, values):
        """The text of a notice, with its $names filled in."""
        return Template(self._templates[kind.lower()]).substitute(values)

    def subject(self, kind, values):
        return Template(self._subjects.get(kind.lower(), self._subjects["other"])).substitute(values)

    def send_at(self, now):
        """`now`, or the end of the quiet hours when `now` is inside them. They may go past midnight."""
        if self._quiet is None:
            return now
        start, end = self._quiet
        clock = now.time()
        inside = start <= clock < end if start <= end else clock >= start or clock < end
        if not inside:
            return now
        day = now.date() if clock < end else now.date() + dt.timedelta(days=1)
        return dt.datetime.combine(day, end)

    def delays(self):
        """The pause before each new attempt, in seconds."""
        pauses = [self._backoff * self._factor ** n / 1000 for n in range(self._attempts - 1)]
        return [min(pause, self._ceiling) if self._ceiling else pause for pause in pauses]

    def message(self, kind, to, values, now):
        """What to hand to the sender: a dict. A phone number gets a text when texts are on, else nothing (None)."""
        text = self.text(kind, values)
        common = {"to": to, "at": self.send_at(now), "timeout": self._timeout, "user_agent": self._user_agent}
        if "@" in to:
            return {**common, "channel": "mail", "subject": self.subject(kind, values), "text": text, **self._mail}
        if self._sms is None:
            return None
        if len(text) > self._sms["longest"]:
            text = text[:self._sms["longest"] - 3] + "..."
        return {**common, "channel": "sms", "text": text, "sender": self._sms["sender"], "token": self._sms["token"]}


def load(env, root=None, environ=None):
    return Notices(v1.load("notices", env, root, environ))
