"""Writes the texts and mails that tell people about their parcel, and says when and how to send them."""
import datetime as dt
from string import Template

from confkit import v2


def _clock(text):
    hours, minutes = text.split(":")
    return dt.time(int(hours), int(minutes))


class Notices:
    def __init__(self, cfg):
        self._timeout = cfg.duration("http.timeout").total_seconds()
        self._user_agent = cfg.text("http.user_agent")
        self._mail = {"host": cfg.text("mail.host"), "port": cfg.integer("mail.port"),
                      "sender": cfg.text("mail.from"), "password": cfg.text("mail.password")}
        self._sms = None
        if cfg.has("sms"):
            self._sms = {"sender": cfg.text("sms.sender"), "token": cfg.text("sms.token"),
                         "longest": cfg.integer("sms.max_length")}
        self._attempts = cfg.integer("retry.attempts")
        self._backoff = cfg.duration("retry.backoff")
        self._factor = cfg.integer("retry.factor")
        self._ceiling = cfg.duration("retry.ceiling", unlimited=True)
        self._quiet = None
        if cfg.has("quiet"):
            self._quiet = (_clock(cfg.text("quiet.from")), _clock(cfg.text("quiet.until")))
        self._subjects = {kind.lower(): text for kind, text in cfg.table("subjects", "text").items()}
        self._templates = {kind.lower(): text for kind, text in cfg.table("templates", "text").items()}
        cfg.done()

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
        pauses = [self._backoff * self._factor ** n for n in range(self._attempts - 1)]
        if self._ceiling is not None:
            pauses = [min(pause, self._ceiling) for pause in pauses]
        return [pause.total_seconds() for pause in pauses]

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
    return Notices(v2.load("notices", env, root, environ))
