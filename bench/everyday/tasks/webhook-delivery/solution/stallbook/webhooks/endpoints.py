"""The register of webhook endpoints: where to send, which events, and the secret that signs."""
import base64
import json
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from stallbook.clock import to_text
from stallbook.errors import BadRequest, Conflict, NotFound
from stallbook.events import TYPES
from stallbook.ids import next_id

SECRET_PREFIX = "whsec_"
SECRET_BYTES = 24
OLD_SECRET_LIVES = timedelta(hours=24)
MOST_ENDPOINTS = 20


def new_secret():
    """whsec_ and 24 random bytes in base64 (the standard alphabet, with padding where it is due)."""
    return SECRET_PREFIX + base64.b64encode(secrets.token_bytes(SECRET_BYTES)).decode("ascii")


def check_url(url):
    if not isinstance(url, str) or len(url) > 500:
        raise BadRequest("url must be text of at most 500 characters")
    try:
        parts = urlsplit(url)
        ok = parts.scheme == "https" and bool(parts.hostname) and not parts.username and not parts.fragment
    except ValueError:
        ok = False
    if not ok:
        raise BadRequest("url must be an https address with no user name and no fragment")
    return url


def check_events(events):
    """The list of entries, each once: "*", "<group>.*" or the name of an event type."""
    if not isinstance(events, list) or not events or not all(isinstance(entry, str) for entry in events):
        raise BadRequest("events must be a list with at least one entry")
    for entry in events:
        if entry == "*" or entry in TYPES:
            continue
        if entry.endswith(".*") and any(name.startswith(entry[:-1]) for name in TYPES):
            continue
        raise BadRequest(f"no event matches {entry!r}")
    return list(dict.fromkeys(events))


class EndpointRegister:
    def __init__(self, db, clock):
        self.db = db
        self.clock = clock

    def create(self, url, events, description=""):
        """Register an endpoint. It is enabled from the start. The answer is the one place, with rotate_secret's,
        that shows the secret."""
        check_url(url)
        events = check_events(events)
        with self.db.transaction():
            if self.db.one("SELECT COUNT(*) AS n FROM webhook_endpoints")["n"] >= MOST_ENDPOINTS:
                raise Conflict(f"there can be at most {MOST_ENDPOINTS} endpoints", code="too_many_endpoints")
            endpoint_id = next_id(self.db, "we_")
            self.db.execute(
                "INSERT INTO webhook_endpoints (id, url, description, events, secret, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (endpoint_id, url, str(description), json.dumps(events), new_secret(), self.clock.now_text()))
        return self.get(endpoint_id)

    def get(self, endpoint_id):
        row = self.db.one("SELECT * FROM webhook_endpoints WHERE id = ?", (endpoint_id,))
        if row is None:
            raise NotFound(f"no webhook endpoint {endpoint_id}")
        return self._endpoint(row)

    def all(self):
        return [self._endpoint(row) for row in self.db.all("SELECT * FROM webhook_endpoints ORDER BY id")]

    def update(self, endpoint_id, url=None, events=None, description=None):
        """Change what is given and leave the rest."""
        with self.db.transaction():
            now = self.get(endpoint_id)
            self.db.execute(
                "UPDATE webhook_endpoints SET url = ?, events = ?, description = ? WHERE id = ?",
                (now["url"] if url is None else check_url(url),
                 json.dumps(now["events"] if events is None else check_events(events)),
                 now["description"] if description is None else str(description), endpoint_id))
        return self.get(endpoint_id)

    def rotate_secret(self, endpoint_id):
        """Give the endpoint a new secret. The one it replaces stays good for 24 hours, so that the partner can change
        over; one that was replaced before that is gone at once."""
        until = to_text(self.clock.now() + OLD_SECRET_LIVES)
        with self.db.transaction():
            old = self.get(endpoint_id)["secret"]
            self.db.execute(
                "UPDATE webhook_endpoints SET secret = ?, previous_secret = ?, previous_secret_expires_at = ?"
                " WHERE id = ?", (new_secret(), old, until, endpoint_id))
        return self.get(endpoint_id)

    def enable(self, endpoint_id):
        with self.db.transaction():
            self.get(endpoint_id)
            self.db.execute("UPDATE webhook_endpoints SET enabled = 1, disabled_reason = NULL WHERE id = ?",
                            (endpoint_id,))
        return self.get(endpoint_id)

    def disable(self, endpoint_id, reason="by hand"):
        with self.db.transaction():
            self.get(endpoint_id)
            self.db.execute("UPDATE webhook_endpoints SET enabled = 0, disabled_reason = ? WHERE id = ?",
                            (reason, endpoint_id))
        return self.get(endpoint_id)

    def delete(self, endpoint_id):
        """Take the endpoint out, with the deliveries that still wait for it. Its dead letters stay."""
        with self.db.transaction():
            self.get(endpoint_id)
            self.db.execute("DELETE FROM webhook_deliveries WHERE endpoint_id = ? AND status = 'pending'", (endpoint_id,))
            self.db.execute("DELETE FROM webhook_endpoints WHERE id = ?", (endpoint_id,))

    @staticmethod
    def _endpoint(row):
        return {
            "id": row["id"],
            "url": row["url"],
            "description": row["description"],
            "events": json.loads(row["events"]),
            "enabled": bool(row["enabled"]),
            "disabled_reason": row["disabled_reason"],
            "secret": row["secret"],
            "previous_secret": row["previous_secret"],
            "previous_secret_expires_at": row["previous_secret_expires_at"],
            "created_at": row["created_at"],
        }
