"""Uses each module of the work dir's relay as version 5 and prints what came out, by module."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(sys.argv[1])
START = 1793606400  # 2026-11-02 08:00 UTC
MS = START * 1000


class Time:
    now = START
    slept = []


def at(seconds):
    Time.now = START + seconds


def use(clock):
    clock.source = lambda: Time.now

    def sleeper(seconds):
        Time.slept.append(round(seconds, 6))
        Time.now += seconds
    clock.sleeper = sleeper


def f_clock(tmp):
    from relay import clock
    out = [clock.now()]
    for s in (0.25, 0.0004, 0.0625, 1.9996):  # 0.0625 is half a millisecond over 62 in binary too
        at(s)
        out.append(clock.now())
    at(0)
    clock.sleep(1500)
    clock.sleep(0)
    return out + [Time.slept[:], clock.now()]


def f_config(tmp):
    from relay import config
    path = tmp / "r.json"
    out = []
    for raw in ({}, {"timeout": 7.5, "retry_first": 0.25, "retry_most": 45, "token_life": 600, "keep_days": 14, "slow_after": 1.2},
                {"timeout": 0.0125, "keep_days": 0.5, "slow_after": 2.3}):
        path.write_text(json.dumps(raw))
        s = config.load(path)
        out.append([s.timeout, s.retry_first, s.retry_most, s.token_life, s.keep, s.slow_after])
    return out


def f_retry(tmp):
    from relay import config, retry
    s = config.Settings()
    out = [retry.delay(s, n) for n in (2, 3, 5, 9, 12)]
    out += [retry.delay(s, 2, h) for h in ("7", "3600", "0", "Mon, 02 Nov 2026 08:00:20 GMT", "Mon, 02 Nov 2026 07:00:00 GMT")]
    gave = []

    def call(limit):
        gave.append(limit)
        Time.now += 0.75
        return "yes" if len(gave) == 4 else None
    out += [retry.run(s, call), gave, Time.slept[:]]
    s.retry_most, s.timeout = 1300, 1000
    gave, slept = [], len(Time.slept)
    out += [retry.run(s, lambda limit: gave.append(limit)), gave[:2], Time.slept[slept:]]
    return out


def f_tokens(tmp):
    import base64
    from relay import tokens
    at(0.7)
    token = tokens.issue("shop", b"key", 90_000)
    body = token.split(".")[1]
    out = [json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))), tokens.check(token, b"key")]
    for s in (89.25, 100, 119.9, 120.1):
        at(s)
        out.append(tokens.check(token, b"key"))
    at(0)
    own = tokens._part(b"{}") + "." + tokens._part(json.dumps({"sub": "own", "exp": START + 10.5}).encode())
    return out + [tokens.check(own + "." + tokens._sign(own, b"key"), b"key"), tokens.check(token, b"other")]


def f_cache(tmp):
    from relay.cache import Cache
    out, c = [], Cache()
    c.put("a", 1)
    c.put("b", 2, ttl=1500)
    for s in (1.4, 1.6, 61.4, 61.6, 299.9, 300.1):
        at(s)
        c.drop_old()
        out.append([c.get("a"), c.get("b"), len(c)])
    c.drop_old(grace=100)
    return out + [c.ttl, len(c), len(Cache(ttl=10, most=5).__dict__) > 0]


def f_journal(tmp):
    from relay import journal
    path = Path(shutil.copy(HERE / "repo/data/journal.log", tmp))
    old = path.read_text()
    at(7200.5)
    journal.write(path, "start")
    journal.write(path, "ask", took=640, carrier="north")
    journal.write(path, "ask", took=9, carrier="coast")
    keep = lambda line: [line["kind"], line["at"], line.get("took"), line.get("carrier")]
    new = path.read_text()
    raw = [x for x in map(json.loads, new[len(old):].splitlines()) if isinstance(x, dict) and x.get("kind") in ("start", "ask")]  # a line that marks the change is the journal's own affair
    fresh = tmp / "new.log"
    journal.write(fresh, "ask", took=12)
    return [[keep(x) for x in journal.read(path)], [keep(x) for x in journal.read(path, since=MS + 120_500)], keep(journal.slowest(path)),
            new.startswith(old), [[x["at"], x.get("took")] for x in raw], [keep(x) for x in journal.read(fresh)], journal.read(tmp / "none")]


def f_store(tmp):
    from relay.store import Store
    path = shutil.copy(HERE / "repo/data/relay.db", tmp)
    at(90_000.125)
    out = []
    for turn in range(3):
        s = Store(path)
        if turn == 1:
            s.seen("NEW", due=MS + 100_000_500)
            s.visit("OLD-1", 250)
            s.visit("NEW", 40)
        out.append([s.get("OLD-1"), s.get("OLD-2"), s.get("NEW"), s.lay("OLD-1"), s.lay("NEW"), s.lay("none"), s.silent(),
                    s.silent(wait=60_000), s.silent(wait=82_800_000), s.by_day()])
        s.db.close()
    s = Store(tmp / "fresh.db")
    s.seen("A", due=MS)
    s.seen("A")
    s.visit("A", 1500)
    s.db.execute("INSERT INTO visits (parcel, stay) VALUES ('B', 1)")
    stamp = s.db.execute("SELECT at FROM visits WHERE parcel = 'B'").fetchone()[0]
    out.append([s.get("A"), s.lay("A"), s.by_day(), stamp > 1e12])
    s.db.close()
    s = Store(tmp / "fresh.db")
    return out + [s.get("A"), s.lay("A")]


def f_inbox(tmp):
    from relay import inbox
    texts = [START, START + 0.0625, str(START), "1793606400.25", MS, MS + 7, str(MS + 250), "2026-11-02T08:00:00Z", "2026-11-02T08:00:00.123", "2026-11-02T10:00:00+02:00", 1793606400.1236]
    return [[inbox.time_of({"time": t}) for t in texts], inbox.newest([{"time": START + 5}, {"time": MS + 5001}, {"time": "2026-11-02T08:00:05"}]),
            inbox.newest([{"time": START + 5, "n": 1}, {"time": MS + 5000, "n": 2}])]


def f_frames(tmp):
    from relay import frames
    return [frames.pack(1, MS + 999).hex(), frames.pack(2, MS, 1500).hex(), frames.pack(3, MS, 90_000_000).hex(), list(frames.unpack(bytes.fromhex("016ae843000078")))]


def f_rules(tmp):
    from relay import rules
    book = [{"when": "age > 7200 and tries >= 2", "then": "call", "after": 90}, {"when": "age >= 0.5", "then": "mail", "after": 1.5}, {"when": "tries == 9", "then": "drop"}]
    at(0.5)
    return [rules.decide(book, MS + 500 - age, tries) for age, tries in ((7_200_001, 2), (7_200_000, 2), (7_200_001, 1), (500, 0), (499, 0), (499, 9))]


def f_schedule(tmp):
    from relay import schedule
    at(12.345)
    names = ("clean", "bill", "sync", "mail")
    return [[schedule.slot(n, e) for n in names for e in (60_000, 3_600_000)], [schedule.next_run(n, 3_600_000) for n in names],
            [schedule.next_run(n, 60_000, MS + 59_999) for n in names], [schedule.missed(n, 900_000, MS - 7_200_000) for n in names]]


def f_rates(tmp):
    from relay import rates
    r, h = rates.Rate(), rates.Histogram()
    for s in (0, 10, 30, 59, 60.5):
        at(s)
        r.hit()
    out = [round(r.per_second(), 9), r.span]
    at(130)
    r.hit()
    few = rates.Rate(span=500)
    few.hit()
    out += [round(r.per_second(), 9), round(few.per_second(), 9)]
    for took in (49, 50, 51, 250, 900, 1000, 2500, 2501, 10_000, 64_000):
        h.observe(took)
    own = rates.Histogram(bounds=(1500, 100_000))
    own.observe(1500)
    return out + [list(h.bounds), h.counts, h.sum, h.text("ask"), own.text("own")]


def f_report(tmp):
    from relay import report
    at(0.4)
    spans = [report.span(d) for d in (999, 1000, 61_999, 7_500_000, 273_600_000, 86_400_000, 0)]
    p = [{"id": "P", "seen": MS - 899_600, "due": MS - 899_600}, {"id": "Q", "seen": MS - 7_500_000, "due": MS - 899_601}, {"id": "R", "seen": MS, "due": None}]
    return [spans, [report.line(x) for x in p], report.partner_file(p, {"P": 5_400_500, "Q": 7})]


def f_ids(tmp):
    from relay import ids
    at(3.999)
    a, b = ids.notice_id(), ids.notice_id()
    return [a.split("-")[0], len(a), a < b, ids.sent_at(a), ids.sent_at("1700000000-0003")]


def f_lease(tmp):
    from relay.lease import Lease
    lease = Lease("me")
    out = [lease.until, lease.life]
    for s in (9.9, 10.1, 25.2):
        at(s)
        out.append([lease.held(), lease.renew(), lease.until])
    short, before = Lease("you", life=500), len(Time.slept)
    short.wait()
    return out + [Time.slept[before:], short.held(), short.renew()]


def f_api(tmp):
    from relay.api import Api
    from relay.store import Store
    s = Store(tmp / "api.db")
    s.seen("A", due=MS + 5)
    s.visit("A", 1234)
    api = Api(s)
    out = [api.parcel("c", "A")]
    for t in (0.75, 3.999, 5, 10.5, 21_600, 21_600.001 + 5):
        at(t)
        out.append(api.parcel("c", "A"))
    return out + [api.parcel("d", "none"), Api(s, pause=2500).parcel("e", "A")[1], api.pause, api.stale]


out = {}
for name, use_it in [(n[2:], f) for n, f in list(globals().items()) if n.startswith("f_")]:
    try:
        from relay import clock
        use(clock)
        Time.now, Time.slept = START, []
        with tempfile.TemporaryDirectory() as tmp:
            out[name] = use_it(Path(tmp))
    except Exception as exc:
        out[name] = f"raises {type(exc).__name__}: {exc}"[:200]
print("\n" + json.dumps(out))
