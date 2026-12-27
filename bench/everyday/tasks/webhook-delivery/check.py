"""Pass when the work's webhooks do in every scenario what docs/webhooks.md says, the shipped tests are there as they were and
pass, and the work has tests of its own that pass too.

drive.py runs the scenarios on the work and reports each request, answer and event. The model below works out from the
same steps, and from the events the work recorded, what the page asks for. The two must agree on every request, in order,
and on every field of every delivery."""
import ast
import base64
import datetime
import hashlib
import hmac
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
DRIVE = HERE / "drive.py"
UTC = datetime.timezone.utc
START = "2026-03-02T08:00:00.120Z"
SECOND, MINUTE, HOUR, DAY = 1000, 60000, 3600000, 86400000
WAITS = [30 * SECOND, 2 * MINUTE, 10 * MINUTE, HOUR, 6 * HOUR]
INTERNAL = {"trader.flagged", "invoice.written_off"}
HOOK = "https://hooks.lanternquay.example/in"
OTHER = "https://api.hollisbarrier.example/v2/stallbook?site=3"
THIRD = "https://events.tamsinworth.example/"
MAIL = "https://relay.example/send"
FIELDS = {"id", "endpoint_id", "event_id", "event_type", "subject", "status", "reason", "attempts", "created_at",
          "next_attempt_at", "last_attempt_at", "last_status", "finished_at"}


def to_ms(text):
    moment = datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)
    return (moment - datetime.datetime(1970, 1, 1, tzinfo=UTC)) // datetime.timedelta(milliseconds=1)


def to_text(ms):
    if ms is None:
        return None
    moment = datetime.datetime(1970, 1, 1, tzinfo=UTC) + datetime.timedelta(milliseconds=ms)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (ms % 1000)


def http_date(ms):
    return format_datetime(datetime.datetime.fromtimestamp(ms // 1000, UTC), usegmt=True)


class Wrong(Exception):
    pass


def outward(value):
    if isinstance(value, dict):
        return {k: outward(v) for k, v in value.items() if k[:1] != "_"}
    return [outward(v) for v in value] if isinstance(value, list) else value


class Model:
    """The page, in memory. Times are milliseconds."""

    def __init__(self, plan):
        self.now = to_ms(plan["start"])
        self.timeout = plan.get("settings", {}).get("webhook_timeout_seconds", 10)
        self.endpoints = dict(plan.get("endpoints", {}))
        self.deliveries = {}  # (seq, endpoint ID) -> delivery
        self.queues = {}
        self.new = []
        self.ids = {}

    # What a step does to the state. `value` is what the work answered.

    def step(self, step, value, events):
        kind, rest = step[0], step[1:]
        if kind != "tick":
            self.new += events
        if kind == "answers":
            self.queues.setdefault(rest[0], []).extend(rest[1])
        elif kind == "advance":
            self.now += rest[0]
        elif kind == "tick":
            self.tick(value, events)
        elif kind == "nightly":
            for key, d in list(self.deliveries.items()):
                if d["status"] != "pending" and d["finished_at"] < self.now - {"delivered": 7, "dead": 30}[d["status"]] * DAY:
                    del self.deliveries[key]
        elif kind == "call":
            self.called(value, *rest)
        elif kind == "state":
            self.state(value)
        elif kind == "replay":
            self.replayed([d for d in self.deliveries.values() if (d["event_id"], d["endpoint_id"]) == tuple(rest)], value)
        elif kind == "replay_nth":
            dead = self.dead()
            if value is None:
                if dead:
                    raise Wrong(f"GET /v1/dead-letters is empty, expected {len(dead)}")
                return
            one = [d for d in dead if [d["event_id"], d["endpoint_id"]] == value[:2]]
            if not one:
                raise Wrong(f"GET /v1/dead-letters has {value[0]} for {value[1]}, which isn't dead")
            self.replayed(one, value[2])

    def called(self, value, method, path, body=None, token="m", query=None):
        status, data = value
        match = re.match(r"^/v1/webhook-endpoints(?:/(we_[0-9]+))?(?:/([a-z-]+))?$", path)
        if not match or method == "GET" or token != "m":
            return
        name, verb = match.groups()
        known = self.endpoints.get(name)
        if name and not known:
            if verb == "replay" and (status, data.get("error", {}).get("code")) == (409, "endpoint_deleted"):
                return  # as good an answer as 404 for an endpoint that was there once
            if status != 404:
                raise Wrong(f"{method} {path} answers {status} for an endpoint that isn't there, expected 404")
            return
        if verb == "replay":
            dead = [d for d in self.dead() if d["endpoint_id"] == name]
            if not known["enabled"]:
                if not dead and (status, data) == (200, {"replayed": 0}):
                    return  # as good an answer: there is no dead letter that can't be replayed
                if status != 409 or data.get("error", {}).get("code") != "endpoint_disabled":
                    raise Wrong(f"replaying all of a disabled endpoint answers {status} {short(data)}, expected 409 endpoint_disabled")
                return
            if status != 200 or data != {"replayed": len(dead)}:
                raise Wrong(f"POST {path} answers {status} {short(data)}, expected 200 and {{'replayed': {len(dead)}}}")
            for d in dead:
                self.revive(d)
            return
        if status not in (200, 201):
            raise Wrong(f"{method} {path} answers {status} {short(data)}")
        if method == "POST" and not name:
            self.endpoints[data["id"]] = {"url": data["url"], "events": data["events"], "secret": data["secret"],
                                          "old": None, "enabled": True, "created_at": to_ms(data["created_at"]), "reason": None}
        elif method == "PUT":
            known.update({k: v for k, v in body.items() if k in ("url", "events")})
        elif method == "DELETE":
            del self.endpoints[name]
            self.deliveries = {k: d for k, d in self.deliveries.items() if d["endpoint_id"] != name or d["status"] != "pending"}
        elif verb == "rotate-secret":
            known["old"], known["old_until"], known["secret"] = known["secret"], self.now + DAY, data["secret"]
        elif verb in ("enable", "disable"):
            known["enabled"], known["reason"] = verb == "enable", None if verb == "enable" else "by hand"

    def replayed(self, found, value):
        status, data = value
        code = data.get("error", {}).get("code") if isinstance(data.get("error"), dict) else None
        found = [d for d in found if d["status"] == "dead"]
        if not found:
            want = (404, "not_found")
        elif found[0]["endpoint_id"] not in self.endpoints:
            want = (409, "endpoint_deleted")
        elif not self.endpoints[found[0]["endpoint_id"]]["enabled"]:
            want = (409, "endpoint_disabled")
        else:
            if status != 200:
                raise Wrong(f"replaying a dead letter answers {status} {short(data)}, expected 200")
            self.revive(found[0])
            self.same(found[0], data, "the answer to a replay")
            return
        if (status, code) != want:
            raise Wrong(f"replaying {'a dead letter' if found else 'what is no dead letter'} answers {status} {code}, "
                        f"expected {want[0]} {want[1]}")

    def revive(self, d):
        d.update(status="pending", reason=None, finished_at=None, next=self.now, tries=0)

    def dead(self):
        return [d for _, d in sorted(self.deliveries.items()) if d["status"] == "dead"]

    # One run.

    def fan_out(self, events):
        for seq, event_id, type_, subject, occurred_at, data in events:
            if "_actor" not in data:
                raise Wrong(f"the event {event_id} in the log has lost its internal field _actor")
            for name, e in sorted(self.endpoints.items()):
                if type_ in INTERNAL or not e["enabled"] or e["created_at"] > to_ms(occurred_at):
                    continue
                if not any(x in ("*", type_) or x[-2:] == ".*" and type_.startswith(x[:-1]) for x in e["events"]):
                    continue
                body = json.dumps({"id": event_id, "type": type_, "occurred_at": occurred_at, "subject": subject,
                                   "data": outward(data)}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                self.deliveries[seq, name] = {
                    "endpoint_id": name, "event_id": event_id, "event_type": type_, "subject": subject, "status": "pending",
                    "reason": None, "attempts": 0, "tries": 0, "created_at": self.now, "next": self.now, "last_attempt_at": None,
                    "last_status": None, "finished_at": None, "body": body, "seq": seq}

    def turn(self):
        blocked = set()
        for (_, name), d in sorted(self.deliveries.items()):
            if d["status"] != "pending":
                continue
            if self.endpoints[name]["enabled"] and d["next"] <= self.now and (name, d["subject"]) not in blocked:
                return d
            blocked.add((name, d["subject"]))
        return None

    def tick(self, value, events):
        sent = [r for r in value["sent"] if r["url"] != MAIL]
        mail = [n for n, r in enumerate(value["sent"]) if r["url"] == MAIL]
        if mail and mail[-1] > len(mail) - 1:
            raise Wrong("webhooks went out before the notices in a tick")
        if value["sent"] and any(r["locked"] for r in value["sent"]):
            raise Wrong("a transaction is open while a request is on its way")
        started = sent[0]["log"] if sent else None
        later = [e for e in events if started is not None and e[0] > started]
        todo, self.new = self.new + [e for e in events if e not in later], later
        self.fan_out(todo)
        for number, request in enumerate(sent + [None], 1):
            d = self.turn()
            if d is None and request is None:
                break
            if request is None:
                if value["raised"]:
                    raise Wrong(f"App.tick() raised {value['raised']}")
                raise Wrong(f"request {number} of a tick is missing: attempt {d['attempts'] + 1} of {d['event_type']} "
                            f"({d['subject']}) to {d['endpoint_id']}")
            if d is None:
                raise Wrong(f"request {number} of a tick should not go out: {request['headers'].get('stallbook-event')} "
                            f"to {request['url']}")
            if self.attempt(d, request, number):
                if not value["raised"]:
                    raise Wrong("an exception that is no TransportError doesn't leave App.tick()")
                if len(sent) != number:
                    raise Wrong("requests go on after an exception that is no TransportError")
                return
        if value["raised"]:
            raise Wrong(f"App.tick() raised {value['raised']}")

    def attempt(self, d, request, number):
        """Compare one request and take its outcome. True when it was cut off."""
        e = self.endpoints[d["endpoint_id"]]
        what = f"request {number} of a tick ({d['event_type']} to {d['endpoint_id']}, attempt {d['attempts'] + 1})"
        try:
            sent_id = json.loads(request["body"]).get("id")
        except (ValueError, AttributeError):
            raise Wrong(f"{what}: the body isn't a JSON object")
        if request["url"] != e["url"] or sent_id != d["event_id"]:
            raise Wrong(f"{what} should be {d['event_id']} to {e['url']}, but is {sent_id} to {request['url']}")
        inside = sorted(set(re.findall(r'"(_[a-z_]+)":', request["body"])) - set(re.findall(r'"(_[a-z_]+)":', d["body"])))
        if inside:
            raise Wrong(f"{what}: the body carries the internal field {inside[0]}")
        if request["body"] != d["body"]:
            raise Wrong(f"{what}: the body is {request['body'][:400]!r}, expected {d['body'][:400]!r}")
        if request["timeout"] != self.timeout:
            raise Wrong(f"{what}: the timeout is {request['timeout']}, expected {self.timeout}")
        headers = request["headers"]
        delivery_id = headers.get("stallbook-delivery", "")
        if not re.match(r"^wd_[0-9]+$", delivery_id):
            raise Wrong(f"{what}: Stallbook-Delivery is {delivery_id!r}, expected an ID with the prefix wd_")
        self.name(d, delivery_id)
        seconds = self.now // 1000
        secrets = [e["secret"]] + ([e["old"]] if e["old"] and self.now < e["old_until"] else [])
        signed = f"{seconds}.{delivery_id}.{d['body']}".encode("utf-8")
        signature = ",".join([f"t={seconds}"] + [
            "v1=" + hmac.new(base64.b64decode(s[6:]), signed, hashlib.sha256).hexdigest() for s in secrets])
        for header, want in (("content-type", "application/json"), ("user-agent", "Stallbook-Webhooks/1"),
                             ("stallbook-event", d["event_type"]), ("stallbook-attempt", str(d["attempts"] + 1)),
                             ("stallbook-signature", signature)):
            got = headers.get(header)
            if got != want:
                raise Wrong(f"{what}: the header {header} is {got!r}, expected {want!r}")
        queue = self.queues.get(e["url"])
        answer = queue.pop(0) if queue else 200
        started = self.now
        if isinstance(answer, dict):
            self.now += answer.get("after", 0)
            if "call" in answer:
                if "called" not in request:
                    raise Wrong(f"{what}: {' '.join(answer['call'][:2])} during the request has no answer")
                self.called(request["called"], *answer["call"])
            answer = answer["status"]
        if answer in ("bug", "stop"):
            return True
        if (d["seq"], d["endpoint_id"]) not in self.deliveries:
            return False  # deleted with its endpoint during the request
        status, extra = answer if isinstance(answer, list) else (answer, {})
        d.update(attempts=d["attempts"] + 1, tries=d["tries"] + 1, last_attempt_at=started, last_status=status)
        if status is not None and 200 <= status < 300:
            self.finish(d, "delivered", None)
        elif status == 410:
            self.finish(d, "dead", "gone")
            e.update(enabled=False, reason="gone")
            for other in self.deliveries.values():
                if other["endpoint_id"] == d["endpoint_id"] and other["status"] == "pending":
                    self.finish(other, "dead", "endpoint_gone")
        elif status is not None and status not in (408, 425, 429) and status < 500:
            self.finish(d, "dead", "rejected")
        elif d["tries"] == 6:
            self.finish(d, "dead", "exhausted")
        else:
            d["next"] = self.now + max(WAITS[d["tries"] - 1], self.asked(status, extra))
        return False

    def asked(self, status, extra):
        text = extra.get("retry-after", "")
        if status not in (429, 503) or not text:
            return 0
        if re.match(r"^[0-9]+$", text):
            return min(int(text) * 1000, 12 * HOUR)
        if not text.endswith("GMT"):
            return 0
        moment = parsedate_to_datetime(text).replace(tzinfo=UTC)
        return min((moment - datetime.datetime(1970, 1, 1, tzinfo=UTC)) // datetime.timedelta(milliseconds=1) - self.now, 12 * HOUR)

    def finish(self, d, status, reason):
        d.update(status=status, reason=reason, finished_at=self.now)

    def name(self, d, delivery_id):
        """A delivery keeps its ID, and no other has it."""
        key = d["seq"], d["endpoint_id"]
        if self.ids.setdefault(key, delivery_id) != delivery_id:
            raise Wrong(f"the delivery of {d['event_id']} to {d['endpoint_id']} was {self.ids[key]} and is now {delivery_id}")
        if [k for k, v in self.ids.items() if v == delivery_id] != [key]:
            raise Wrong(f"two deliveries have the ID {delivery_id}")

    # What the API shows.

    def state(self, value):
        self.compare(self.dead(), value["dead"], "GET /v1/dead-letters")
        if set(value["endpoints"]) != set(self.endpoints):
            raise Wrong(f"the register has {sorted(value['endpoints'])}, expected {sorted(self.endpoints)}")
        for name, e in sorted(self.endpoints.items()):
            if value["register"][name] != [e["enabled"], e["reason"]]:
                raise Wrong(f"enabled and disabled_reason of {name} are {value['register'][name]}, expected {[e['enabled'], e['reason']]}")
        for name, items in value["endpoints"].items():
            want = [d for _, d in sorted(self.deliveries.items()) if d["endpoint_id"] == name]
            self.compare(want, items, f"GET /v1/webhook-endpoints/{name}/deliveries")

    def compare(self, want, items, where):
        if not isinstance(items, list):
            raise Wrong(f"{where} answers {items.get('status')}, expected 200")
        have = [(d.get("event_id"), d.get("endpoint_id")) for d in items]
        should = [(d["event_id"], d["endpoint_id"]) for d in want]
        if have != should:
            missing = [x for x in should if x not in have]
            stray = [x for x in have if x not in should]
            raise Wrong(f"{where} lacks {missing[0]}" if missing else f"{where} has {stray[0]}, which should not be there"
                        if stray else f"{where} isn't in the order of the events and the endpoints")
        for d, item in zip(want, items):
            self.same(d, item, where)

    def same(self, d, item, where):
        if set(item) != FIELDS:
            raise Wrong(f"{where}: a delivery has the fields {sorted(item)}, expected {sorted(FIELDS)}")
        if not re.match(r"^wd_[0-9]+$", str(item["id"])):
            raise Wrong(f"{where}: the ID {item['id']!r} hasn't the prefix wd_")
        self.name(d, item["id"])
        want = {k: d[k] for k in ("endpoint_id", "event_id", "event_type", "subject", "status", "reason", "attempts", "last_status")}
        want.update(created_at=to_text(d["created_at"]), last_attempt_at=to_text(d["last_attempt_at"]),
                    finished_at=to_text(d["finished_at"]),
                    next_attempt_at=to_text(d["next"]) if d["status"] == "pending" else None)
        for field, expected in want.items():
            if item[field] != expected or isinstance(item[field], bool):
                raise Wrong(f"{where}: {field} of {d['event_type']} ({d['subject']}) for {d['endpoint_id']} is "
                            f"{item[field]!r}, expected {expected!r}")


def short(data):
    return json.dumps(data)[:160]


# The scenarios. Every one starts on a Monday, with the market, three traders and what `endpoints` says.

PITCHES = [{"code": f"{row}{n}", "metres": 2 + n, "power": n % 2 == 0, "corner": n == 1} for row in "AB" for n in (1, 2, 3, 4)]
MARKET = ["call", "POST", "/v1/markets", {"name": "Vättern Square", "town": "Skelwick", "weekday": 5, "opens": "08:00",
                                          "closes": "15:00", "pitches": PITCHES}]
TRADERS = [["call", "POST", "/v1/traders", {"name": name, "trade": trade, "email": email}] for name, trade, email in (
    ("Zoë Brânză", "food", "zoe@branza.example"), ("Ōtsuka & Daughters \"Ceramics\"", "crafts", "hello@otsuka.example"),
    ("Pell / Harrow", "plants", "pell@harrow.example"))]
SATURDAYS = ["2026-03-07", "2026-03-14", "2026-03-21", "2026-04-25"]
TICK, STATE, NIGHTLY = ["tick"], ["state"], ["nightly"]


def endpoint(url=HOOK, events=("*",)):
    return ["call", "POST", "/v1/webhook-endpoints", {"url": url, "events": list(events)}]


def on_endpoint(number, verb):
    return ["call", "POST", f"/v1/webhook-endpoints/we_{number:06d}/{verb}"]


def hold(pitch="A1", day=0, trader=1):
    return ["call", "POST", "/v1/bookings", {"market_id": "MK-000001", "pitch": pitch, "day": SATURDAYS[day],
                                             "trader_id": f"TR-{trader:06d}", "source": "phone"}]


def booking(number, verb, **body):
    return ["call", "POST", f"/v1/bookings/BK-{number:06d}/{verb}", body or None]


def invoice(number, verb, **body):
    return ["call", "POST", f"/v1/invoices/IN-{number:06d}/{verb}", body]


def later(ms):
    return ["advance", ms]


def during(call=None, after=0, status=200):
    """An entry of a queue: what happens while the request is on its way, and then the answer."""
    return dict({"after": after, "status": status}, **({"call": call} if call else {}))


def answers(*entries, url=HOOK):
    return ["answers", url, list(entries)]


def directed():
    """name -> (steps, more of the plan)"""
    base = [MARKET] + TRADERS + [later(SECOND)]
    one = base + [endpoint(), later(SECOND)]
    out = {}
    out["a request"] = (one + [hold(), later(480), TICK, STATE, TICK, booking(1, "confirm"),
                               later(700), TICK, STATE], {"settings": {"webhook_timeout_seconds": 7}})
    out["internal fields"] = (one + [
        hold(), booking(1, "confirm"), invoice(1, "payment-failed", code="declined", text="Karte abgelehnt – später", terminal_ref="T9-1"),
        invoice(1, "pay", terminal_ref="T9-2"), booking(1, "cancel", reason="ill", note="again"), TICK, STATE], {})
    out["internal types"] = (one + [
        endpoint(OTHER, ["trader.flagged", "invoice.*"]), later(SECOND), hold(), booking(1, "confirm"),
        ["call", "PUT", "/v1/traders/TR-000002/risk", {"score": 75}], booking(1, "cancel", reason="moved away"), TICK, STATE], {})
    out["subscriptions"] = (base + [
        endpoint(HOOK, ["booking.held", "booking.*"]), endpoint(OTHER, ["invoice.*", "market.closed"]), endpoint(THIRD, ["invoice.paid"]),
        later(SECOND), hold(), booking(1, "confirm"), booking(1, "move", pitch="B4"),
        invoice(1, "payment-failed", code="x", text="Try again", terminal_ref="T1"), invoice(1, "pay", terminal_ref="T2"),
        ["call", "POST", "/v1/markets/MK-000001/closures", {"day": SATURDAYS[1], "reason": "Frost"}], TICK, STATE,
        ["call", "PUT", "/v1/webhook-endpoints/we_000003", {"events": ["booking.moved"]}], booking(1, "move", pitch="B3"), TICK, STATE], {})
    out["created later"] = (base + [
        hold(), endpoint(), hold("A2"), later(1), endpoint(OTHER), hold("A3"), later(SECOND), TICK, STATE], {})
    out["order by subject"] = (one + [
        hold(), hold("A2", trader=2), booking(1, "confirm"), booking(2, "confirm"), answers(500, 200, 200, None), TICK, STATE, TICK,
        later(29999), TICK, later(1), TICK, STATE, invoice(1, "pay", terminal_ref="T1"), later(MINUTE), TICK, STATE], {})
    out["order after a dead one"] = (one + [
        hold(), booking(1, "confirm"), invoice(1, "pay", terminal_ref="T1"), answers(404, 503, 400), TICK, STATE,
        later(30 * SECOND), TICK, STATE], {})
    out["order over endpoints"] = (base + [
        endpoint(THIRD), endpoint(HOOK), endpoint(OTHER), later(SECOND), hold(), hold("A2", trader=2), booking(1, "confirm"), hold("A3"),
        answers(500, 200, 502, url=HOOK), answers(200, None, url=THIRD), TICK, STATE, later(30 * SECOND), hold("A4"), TICK, STATE], {})
    schedule = [TICK]
    for wait in WAITS:
        schedule += [later(wait - 1), TICK, later(1), TICK, STATE]
    out["six tries"] = (one + [hold(), booking(1, "confirm"), answers(500, None, 408, 425, 599, 429)] + schedule + [TICK], {})
    now = to_ms(START) + 3 * SECOND
    dates = [http_date(now + 5 * MINUTE), http_date(now + 3 * HOUR), http_date(now - HOUR), http_date(now + 9 * DAY)]
    for n, asked in enumerate(["45", "10", "86400", "0", "soon", "12.5", "2026-03-02T09:00:00Z"] + dates + ["9" * 20]):
        steps = one + [hold(), later(SECOND), answers([429 if n % 2 else 503, {"retry-after": asked}], [500, {"retry-after": "4000"}], 200),
                       TICK, STATE, later(30 * SECOND), TICK, later(12 * HOUR - 30 * SECOND - 1), TICK, later(1), TICK, STATE]
        out[f"Retry-After: {asked}"] = (steps, {})
    out["Retry-After with a late try"] = (one + [
        hold(), answers(500, 500, 500, 500, [429, {"retry-after": "60"}], [503, {"retry-after": "60"}])] + schedule, {})
    statuses = [201, 204, 299, 300, 301, 302, 304, 307, 400, 401, 403, 404, 405, 408, 409, 422, 425, 429, 451, 499, 500, 501, 502, 503, 504, 599]
    steps = list(one)
    for n, status in enumerate(statuses):
        steps += [["call", "POST", "/v1/traders", {"name": f"Trader {n}", "trade": "crafts", "email": f"t{n}@stalls.example"}],
                  answers(status), TICK]
    out["statuses"] = (steps + [STATE], {})
    out["410"] = (base + [
        endpoint(HOOK), endpoint(OTHER), later(SECOND), hold(), hold("A2"), booking(1, "confirm"), answers(500), TICK, STATE, booking(2, "confirm"),
        answers(410), later(5 * SECOND), TICK, STATE, ["call", "GET", "/v1/webhook-endpoints/we_000001"], hold("A3"), TICK,
        ["replay", "ev_000004", "we_000001"], on_endpoint(1, "replay"), on_endpoint(1, "enable"), later(MINUTE), hold("A4"), TICK, STATE,
        on_endpoint(1, "replay"), STATE, TICK, STATE], {})
    out["a changed secret"] = (one + [
        hold(), answers(500, 500), TICK, on_endpoint(1, "rotate-secret"), later(30 * SECOND), TICK, later(DAY - 30 * SECOND - 1), TICK,
        hold("A2"), booking(1, "confirm"), answers(503, 503), later(1), TICK, STATE, on_endpoint(1, "rotate-secret"), later(SECOND),
        on_endpoint(1, "rotate-secret"), later(MINUTE), TICK, STATE], {})
    out["a changed address"] = (one + [
        hold(), answers(500), TICK, ["call", "PUT", "/v1/webhook-endpoints/we_000001", {"url": OTHER, "events": ["market.closed"]}],
        later(30 * SECOND), hold("A2"), TICK, STATE], {})
    out["disabled by hand"] = (one + [
        hold(), booking(1, "confirm"), answers(500), TICK, on_endpoint(1, "disable"), later(MINUTE), TICK, STATE, hold("A2"), TICK,
        later(33 * DAY), NIGHTLY, TICK, STATE, hold("A3", 3), on_endpoint(1, "enable"), hold("A4", 3), TICK, STATE], {})
    out["deleted"] = (base + [
        endpoint(HOOK), endpoint(OTHER), later(SECOND), hold(), hold("A2"), answers(400, 200), TICK, hold("A3"), booking(1, "confirm"),
        answers(500, 500), TICK, STATE, ["call", "DELETE", "/v1/webhook-endpoints/we_000001"], STATE, later(MINUTE), hold("A4"), TICK, STATE,
        ["replay", "ev_000004", "we_000001"], ["call", "GET", "/v1/webhook-endpoints/we_000001/deliveries"], NIGHTLY, STATE,
        later(8 * DAY), NIGHTLY, STATE, later(23 * DAY), NIGHTLY, STATE], {})
    out["a replay"] = (one + [
        hold(), booking(1, "confirm"), answers(404, 200, 500), TICK, STATE, ["replay", "ev_000004", "we_000001"], STATE, answers(500, 500),
        TICK, STATE, later(30 * SECOND), TICK, booking(1, "move", pitch="B2"), later(2 * MINUTE - 1), TICK, later(1), TICK, STATE,
        ["replay", "ev_000004", "we_000001"], ["replay", "ev_000099", "we_000001"]], {})
    out["a replay goes first"] = (one + [
        hold(), booking(1, "confirm"), invoice(1, "pay", terminal_ref="T1"), answers(400, 503), TICK, ["replay", "ev_000004", "we_000001"],
        later(MINUTE), answers(None), TICK, STATE, later(29 * SECOND), TICK, later(SECOND), TICK, STATE], {})
    out["a replay has six tries"] = (one + [
        hold(), answers(*[500] * 6)] + schedule + [["replay", "ev_000004", "we_000001"], answers(*[None] * 6)] + schedule
        + [on_endpoint(1, "replay"), answers(200), TICK, STATE], {})
    out["replay all"] = (base + [
        endpoint(HOOK), endpoint(OTHER), later(SECOND), hold(), hold("A2"), booking(1, "confirm"), answers(400, 401, 403, 404),
        answers(422, url=OTHER), TICK, STATE, on_endpoint(1, "disable"), on_endpoint(1, "replay"), ["replay", "ev_000004", "we_000001"],
        on_endpoint(1, "enable"), on_endpoint(1, "replay"), STATE, TICK, STATE, on_endpoint(1, "replay"), on_endpoint(7, "replay")], {})
    out["the nightly clean-up"] = (one + [
        hold(), hold("A2"), booking(2, "confirm"), answers(400, 200, 404), TICK, later(6 * DAY), NIGHTLY, STATE, later(DAY + SECOND), TICK, NIGHTLY,
        STATE, later(20 * DAY), TICK, NIGHTLY, STATE, ["replay", "ev_000004", "we_000001"], answers(500), TICK, NIGHTLY, later(MINUTE),
        TICK, STATE, later(3 * DAY + SECOND), NIGHTLY, STATE, ["replay", "ev_000006", "we_000001"], later(4 * DAY), NIGHTLY, STATE], {})
    out["a stop"] = (base + [
        endpoint(HOOK), endpoint(OTHER), later(SECOND), hold(), hold("A2"), hold("A3"), answers(200, 500, "stop"), TICK, STATE, later(SECOND), TICK,
        STATE, later(MINUTE), answers("stop"), TICK, answers("stop"), TICK, TICK, STATE], {})
    out["a bug"] = (one + [
        hold(), hold("A2"), booking(1, "confirm"), answers(500, "bug", "bug"), TICK, TICK, STATE, TICK, STATE, ["reopen"], later(MINUTE), TICK, STATE], {})
    out["the partner calls back"] = (one + [
        hold(), hold("A2"), answers(200, {"call": ["POST", "/v1/bookings/BK-000001/confirm", None], "status": 200},
                                    {"call": ["POST", "/v1/bookings/BK-000002/cancel", {"reason": "no"}], "status": 500}),
        booking(2, "confirm"), TICK, STATE, TICK, STATE, later(MINUTE), TICK, STATE], {})
    out["requests that take their time"] = (one + [
        hold(), booking(1, "confirm"), hold("A2"), answers(during(after=8 * SECOND, status=500), during(after=40 * SECOND),
                                                           during(after=3500, status=[429, {"retry-after": "150"}])), TICK, STATE,
        later(2 * MINUTE + 29999), TICK, answers(during(after=10 * SECOND, status=None)), later(1), TICK, STATE,
        answers(during(after=700, status=404), during(after=5 * SECOND, status=[503, {"retry-after": "86400"}])), later(10 * MINUTE), TICK, STATE,
        later(12 * HOUR - 1), TICK, later(1), answers(during(after=2 * SECOND, status=410)), hold("A3"), TICK, STATE], {})
    out["a secret that ends during a run"] = (one + [
        hold(), hold("A2"), on_endpoint(1, "rotate-secret"), later(DAY - 5 * SECOND), answers(during(after=5 * SECOND)), TICK, STATE], {})
    steps = base + [endpoint(OTHER)]
    for number, status in enumerate([200, 500, 410, 404, None], 2):
        steps += [endpoint(), later(SECOND), hold(PITCHES[number]["code"]), booking(number - 1, "confirm"),
                  answers(during(["DELETE", f"/v1/webhook-endpoints/we_{number:06d}"], SECOND, status)), TICK, STATE, later(MINUTE), TICK, STATE]
    out["deleted during a request"] = (steps, {})
    out["changed during a request"] = (base + [
        endpoint(), endpoint(OTHER), later(SECOND), hold("B3"), answers(500, url=OTHER), TICK, on_endpoint(2, "disable"),
        hold(), hold("A2"), hold("A3"), answers(during(["PUT", "/v1/webhook-endpoints/we_000001", {"url": THIRD}], status=500)),
        answers(during(["POST", "/v1/webhook-endpoints/we_000001/disable"], status=None), url=THIRD), TICK, STATE,
        on_endpoint(1, "enable"), later(30 * SECOND), answers(400, during(["POST", "/v1/webhook-endpoints/we_000001/rotate-secret"]),
                                                              during(["POST", "/v1/webhook-endpoints/we_000002/enable"]), url=THIRD), TICK, STATE,
        hold("A4"), hold("B1"), answers(during(["POST", "/v1/webhook-endpoints/we_000001/replay"], status=403), url=THIRD), TICK, STATE,
        hold("B2"), answers(during(["POST", "/v1/webhook-endpoints/we_000001/disable"], status=410), url=THIRD), TICK, STATE], {})
    out["the last job"] = (one + [
        hold(), hold("A2"), booking(2, "confirm"), later(30 * MINUTE), TICK, STATE], {"settings": {"mail_url": MAIL}})
    out["many events"] = (base + [
        endpoint(HOOK, ["trader.*"]), later(SECOND)]
        + [["call", "POST", "/v1/traders", {"name": f"Trader {n}", "trade": "crafts", "email": f"t{n}@stalls.example"}] for n in range(230)]
        + [answers(*[400] * 215), TICK, STATE], {})
    return out


def pick(rng, items):
    """random() gives the same numbers on every Python; choice() doesn't promise to."""
    return items[int(rng.random() * len(items))]


def mixed(seed):
    """Steps in a random order. A call that is refused is fine: only what gets into the event log matters. In every fourth
    the requests take their time."""
    rng = random.Random(seed)
    steps, held, endpoints = [MARKET] + TRADERS, 0, 0
    urls = [HOOK, OTHER, THIRD]
    lists = [["*"], ["booking.*"], ["booking.*", "invoice.*"], ["invoice.*", "trader.registered"], ["booking.confirmed", "invoice.payment.failed"]]
    bad = [500, 503, None, 404, 410, [429, {"retry-after": "300"}], [503, {"retry-after": "7"}], 302, 408, 502,
           [503, {"retry-after": http_date(to_ms(START) + 5 * HOUR)}], [429, {"retry-after": "tomorrow"}], "stop", "bug"]
    for _ in range(2):
        steps += [endpoint(urls[endpoints], pick(rng, lists)), later(pick(rng, [0, 5, SECOND]))]
        endpoints += 1
    for number in range(70):
        roll = rng.random()
        some = f"we_{1 + int(rng.random() * endpoints):06d}"
        if roll < 0.17:
            steps.append(hold(pick(rng, PITCHES)["code"], int(rng.random() * 3), 1 + int(rng.random() * 3)))
            held += 1
        elif roll < 0.40 and held:
            n = 1 + int(rng.random() * held)
            steps.append(pick(rng, [booking(n, "confirm"), booking(n, "confirm"), booking(n, "move", pitch=pick(rng, PITCHES)["code"]),
                                    booking(n, "cancel", reason="plans", note="n"), invoice(n, "pay", terminal_ref="T"),
                                    invoice(n, "payment-failed", code="c", text="No", terminal_ref="T")]))
        elif roll < 0.55:
            steps.append(answers(*[pick(rng, bad) if rng.random() < 0.7 else 200 for _ in range(4)], url=pick(rng, urls)))
        elif roll < 0.80:
            steps += [later(pick(rng, [1, 7 * SECOND, 30 * SECOND, 2 * MINUTE, 10 * MINUTE, HOUR, 6 * HOUR, DAY])), TICK]
        elif roll < 0.85:
            steps.append(["replay_nth", int(rng.random() * 9)])
        elif roll < 0.88:
            steps.append(on_endpoint(int(some[3:]), "replay"))
        elif roll < 0.95:
            steps.append(on_endpoint(int(some[3:]), pick(rng, ["enable", "enable", "enable", "disable", "rotate-secret"])))
        elif roll < 0.96:
            steps.append(["call", "DELETE", f"/v1/webhook-endpoints/{some}"])
        elif roll < 0.975 and endpoints < 5:
            steps.append(endpoint(pick(rng, urls), pick(rng, lists)))
            endpoints += 1
        elif roll < 0.985:
            steps.append(["reopen"])
        else:
            steps += [later(8 * DAY), NIGHTLY]
        if number % 9 == 8:
            steps.append(STATE)
    for step in steps if seed % 4 == 3 else []:
        if step[0] == "answers":
            step[2] = [each if each in ("stop", "bug") else during(after=pick(rng, [150, 9 * SECOND, 45 * SECOND]), status=each)
                       for each in step[2]]
    return steps + [TICK, STATE]


def follow(plan, trace):
    model = Model(plan)
    steps = [[None]] + plan["steps"]
    for step, seen in zip(steps, trace):
        if "error" in seen:
            raise Wrong(f"the step {short(step)} raised {seen['error']}")
        model.step(step, seen["value"], seen["events"])
    if len(trace) != len(steps):
        raise Wrong("the scenario broke off")
    return model


def run(plans, work=WORK):
    traces = passcheck.probe(work, DRIVE, {"scenarios": plans}, timeout=100)
    if not isinstance(traces, list) or len(traces) != len(plans):
        return None
    return traces


def check_scenarios(plans):
    traces = run(plans)
    if traces is None:
        return "the service doesn't start, or a run of it didn't end in a minute"
    for plan, trace in zip(plans, traces):
        try:
            follow(plan, trace)
        except Wrong as why:
            return f"{plan['name']}: {why}"
    return ""


def old_database(folder):
    """A database of the shipped version with endpoints and events, and what the model must know of it."""
    path = str(Path(folder) / "old.db")
    steps = [MARKET] + TRADERS + [endpoint(HOOK), endpoint(OTHER, ["booking.*"]), later(SECOND), hold(), hold("A2"), booking(2, "confirm"), TICK,
                                  hold("A3"), booking(3, "confirm"), on_endpoint(1, "rotate-secret"), ["keep", path]]
    plan = {"name": "old", "start": START, "steps": steps}
    traces = run([plan], SHIPPED)
    if traces is None:
        raise RuntimeError("the shipped version doesn't run")
    model = Model(plan)
    for step, seen in zip([[None]] + steps, traces[0]):
        if "error" in seen:
            raise RuntimeError(f"the shipped version fails at {short(step)}: {seen['error']}")
        if step[0] != "tick":  # it sends nothing
            model.step(step, seen["value"], [])
    return path, model


def check_upgrade():
    with tempfile.TemporaryDirectory() as folder:
        path, before = old_database(folder)
        steps = [later(0), booking(1, "confirm"), hold("A4"), TICK, STATE, answers(500), booking(2, "move", pitch="B1"), TICK, STATE,
                 later(HOUR), TICK, STATE]
        plan = {"name": "switching on", "start": to_text(before.now), "steps": steps, "database": path, "endpoints": before.endpoints}
        traces = run([plan])
        if traces is None:
            return "switching on: a database of the shipped version doesn't open"
        if "events" in traces[0][0]:
            traces[0][0]["events"] = []  # the log as it was on the day of the upgrade
        try:
            follow(plan, traces[0])
        except Wrong as why:
            return f"switching on: {why}"
    return ""


def check_routes():
    """Pages, filters, roles, bodies and errors of the four routes."""
    lists = "/v1/webhook-endpoints/we_000001/deliveries"
    steps = [MARKET] + TRADERS + [later(SECOND), endpoint(HOOK), endpoint(OTHER), later(SECOND)] + [hold(p["code"]) for p in PITCHES[:7]] + [
        answers(400, 200, 400, 503, 403, 200, 400), answers(404, url=OTHER), TICK]
    first = len(steps) + 1
    asks = [
        ["GET", lists, None, "v", {"limit": "3"}], ["GET", lists, None, "v", {"limit": "200", "status": "dead"}],
        ["GET", lists, None, "v", {"status": "pending"}], ["GET", lists, None, "v", {"status": "delivered", "limit": "1"}],
        ["GET", "/v1/dead-letters", None, "v", {"limit": "2"}], ["GET", "/v1/dead-letters", None, "v", {"endpoint_id": "we_000002"}],
        ["GET", "/v1/dead-letters", None, "c", {"endpoint_id": "we_000009"}], ["GET", "/v1/dead-letters", None, "v", {"limit": "0"}],
        ["GET", lists, None, "v", {"limit": "x"}], ["GET", "/v1/webhook-endpoints/we_000009/deliveries", None, "v", {}],
        ["POST", "/v1/dead-letters/wd_999999/replay", None, "m", {}], ["POST", "/v1/dead-letters/wd_999999/replay", None, "c", {}],
        ["POST", "/v1/webhook-endpoints/we_000001/replay", None, "c", {}], ["POST", "/v1/webhook-endpoints/we_000001/replay", None, "v", {}],
        ["GET", "/v1/dead-letters", None, "nobody", {}]]
    unknown = [["replay", "ev_000004", "we_000001", {"force": True}], on_endpoint(1, "replay") + [{"since": "2026-03-01"}]]
    traces = run([{"name": "routes", "start": START, "steps": steps + [["call"] + ask for ask in asks] + unknown}])
    if traces is None or len(traces[0]) != first + len(asks) + len(unknown):
        return f"the routes: {(traces or [[{}]])[0][-1].get('error', 'the service does not start')}"
    got = [seen["value"] for seen in traces[0][first:]]
    events = [f"ev_{n:06d}" for n in range(4, 11)]
    want = [(events[:3], True), ([events[0], events[2], events[4], events[6]], False), ([events[3]], False), ([events[1]], True),
            ([events[0], events[0]], True), ([events[0]], False), ([], False), 400, 400, 404, 404, 403, 403, 403, 401]
    for ask, (status, data), expected in zip(asks, got, want):
        what = f"the routes: {ask[0]} {ask[1]} {json.dumps(ask[4])} as {ask[3]}"
        if isinstance(expected, int):
            if status != expected:
                return f"{what} answers {status}, expected {expected}"
            continue
        if status != 200 or set(data) != {"items", "next"}:
            return f"{what} answers {status} with {sorted(data)}, expected 200 with items and next"
        found = [item.get("event_id") for item in data["items"]]
        if found != expected[0]:
            return f"{what} has {found}, expected {expected[0]}"
        if data["next"] != (data["items"][-1]["id"] if expected[1] else None):
            return f"{what}: next is {data['next']!r}"
    for what, body, (status, _) in zip(("one dead letter", "all of an endpoint"), [step[-1] for step in unknown], got[len(asks):]):
        if status != 400:
            return f"the routes: replaying {what} with the unknown field {short(body)} answers {status}, expected 400"
    return ""


# Runs tests, with a database that doesn't wait for the disk.
START_TESTS = """
import sqlite3, sys, unittest
sys.dont_write_bytecode = True
connect = sqlite3.connect
def light(*args, **more):
    conn = connect(*args, **more)
    conn.execute("PRAGMA synchronous = OFF")
    conn.execute("PRAGMA journal_mode = MEMORY")
    return conn
sqlite3.connect = light
sys.path[:0] = [sys.argv[1], sys.argv[2]]
unittest.main(module=None, argv=["unittest", "discover", "-s", sys.argv[1] + "/tests", "-t", sys.argv[1]])
"""


def tests_fail(folder, package, whose):
    """What is wrong with the tests in folder/tests on a package, or nothing."""
    try:
        res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(folder), str(package)], cwd=folder, capture_output=True,
                             text=True, errors="replace", timeout=100)
    except subprocess.TimeoutExpired:
        return f"{whose} tests don't end"
    if res.returncode != 0 or not re.search(r"Ran [1-9]\d+ tests", res.stderr):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"{whose} tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def tests_in(folder):
    """(file, class, name) of each test -> what it does, whatever its layout and comments."""
    found = {}
    for path in sorted(folder.rglob("*.py")):
        try:
            tree = ast.parse(path.read_bytes())
        except (OSError, SyntaxError, ValueError):
            continue
        for node in tree.body:
            for each in node.body if isinstance(node, ast.ClassDef) else [node]:
                if isinstance(each, ast.FunctionDef) and each.name.startswith("test"):
                    found[path.relative_to(folder).as_posix(), node.name, each.name] = ast.dump(each)
    return found


def check_tests():
    """The shipped tests as they were shipped, on the work's package. Then the work's own tests: it may add to a shipped file, but
    each shipped test must still be in it as it was."""
    shipped, own = tests_in(SHIPPED / "tests"), tests_in(WORK / "tests")
    for (name, _, test), does in shipped.items():
        if own.get((name, _, test)) != does:
            return f"{test} of tests/{name} isn't there as it was shipped"
    if len(own) == len(shipped):
        return "there is no new test in tests/"
    with tempfile.TemporaryDirectory() as folder:
        root, copy = Path(folder) / "shipped", Path(folder) / "work"
        shutil.copytree(SHIPPED / "tests", root / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(WORK, copy, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        return tests_fail(root, WORK, "shipped") or tests_fail(copy, copy, "the work's own")


def main():
    plans = [dict({"name": name, "start": START, "steps": steps}, **more) for name, (steps, more) in directed().items()]
    mixes = [{"name": f"mixed scenario {seed}", "start": START, "steps": mixed(seed)} for seed in range(32)]
    reason = (check_scenarios(plans) or check_upgrade() or check_routes() or check_scenarios(mixes) or check_tests())
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


main()
