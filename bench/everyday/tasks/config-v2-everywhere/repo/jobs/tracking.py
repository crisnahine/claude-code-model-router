"""Tells which parcels need a fresh look at the carrier's tracking page. On config v2 since October (the pilot)."""
from confkit import v2


class Tracking:
    def __init__(self, cfg):
        self._timeout = cfg.duration("http.timeout")
        self._user_agent = cfg.text("http.user_agent")
        self._token = cfg.text("http.token")
        self._pages = {code.lower(): url for code, url in cfg.table("pages", "text").items()}
        self._fresh_for = cfg.table("fresh_for", "duration", unlimited=True)
        self._alert = None
        if cfg.has("alert"):
            self._alert = (cfg.duration("alert.silent_for"), cfg.text("alert.mail"))
        cfg.done()

    def request(self, carrier, ref):
        """What to ask the carrier: a dict with url, headers and timeout in seconds."""
        page = self._pages.get(carrier.lower())
        if page is None:
            raise LookupError(f"no tracking page for carrier {carrier}")
        return {"url": page.replace("{ref}", ref),
                "headers": {"User-Agent": self._user_agent, "Authorization": f"Bearer {self._token}"},
                "timeout": self._timeout.total_seconds()}

    def is_stale(self, state, seen_at, now):
        """Whether what we know of a parcel in `state` is too old. An unlimited state never is."""
        fresh_for = self._fresh_for[state]
        return fresh_for is not None and now - seen_at >= fresh_for

    def alert_for(self, seen_at, now):
        """The address to warn about a parcel that nobody has seen for too long, or None."""
        if self._alert and now - seen_at > self._alert[0]:
            return self._alert[1]
        return None


def load(env, root=None, environ=None):
    return Tracking(v2.load("tracking", env, root, environ))
