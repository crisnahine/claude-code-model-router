"""Pass when the shipped tests still pass and Pennant accepts each mail exactly once in every scenario, as docs/queue.md
promises.

drive.py runs the scenarios on the work: lives of a worker that are killed at an SQL statement, a request, an answer or a
sleep, with time between them, and a relay that is down or slow, asks to wait or doesn't answer. What it reports is
compared here with what each scenario needs."""
import importlib.util
import random
import re
import resource
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
MINUTE, HOUR, DAY = 60, 3600, 86400
LONGEST = 270  # seconds for all scenarios, on a machine that may be busy. drive.py stops a life after 30 seconds of CPU time.
SUBJECTS = {"Welcome to": "welcome", "Your order": "order_shipped", "Your link": "password_link"}


def kind(subject):
    if subject.startswith("Your order") and subject.endswith("waits for you"):
        return "parcel_waiting"
    return next((k for start, k in SUBJECTS.items() if subject.startswith(start)), "newsletter")


def shaped(look):
    """Whether what Postroom tells has the form that docs/architecture.md gives it."""
    def rows(value):
        return isinstance(value, list) and all(isinstance(row, dict) for row in value)

    trace = look["trace"]
    return (rows(look["waiting"]) and isinstance(look["ended"], dict) and all(rows(some) for some in look["history"].values())
            and (trace is None or isinstance(trace, dict) and isinstance(trace.get("mail"), dict) and rows(trace.get("relay"))))


class Plan:
    """A scenario with what should come of it. `need` counts the mails of each (address, kind)."""

    def __init__(self, name, **relay):
        self.name, self.relay, self.lives = name, relay, []
        self.need, self.may, self.by, self.useless = Counter(), {}, {}, {}
        self.buried = 0

    def life(self, *calls, **how):
        self.lives.append({"calls": [list(c) for c in calls], **how})
        for name, *rest in calls:
            if name == "sign_up":
                self.need[rest[0], "welcome"] += 1
            elif name in ("order_shipped", "parcel_waiting", "password_link"):
                self.need[rest[0], name] += 1
        return self

    def look(self, seconds, *trace, **how):
        """The last life: works in peace and tells what it knows."""
        self.emails = sorted({email for email, _ in self.need})
        self.lives.append({"calls": [["work", seconds], ["look", self.emails, *trace]], **how})
        return self

    def json(self):
        return {"relay": self.relay, "lives": self.lives}

    def wrong(self, got):
        """What is wrong with the outcome, or an empty string."""
        if got.get("error"):
            return f"a worker ends with {got['error']}"
        if not shaped(got["looks"][-1]):
            return "waiting(), ended(), history() or trace() doesn't give what docs/architecture.md says"
        came, history = Counter((m["to"], kind(m["subject"])) for m in got["accepted"]), got["looks"][-1]["history"]
        need = dict(self.need)
        for mail, allowed in self.may.items():  # which of these it is depends on the moment of the kill
            if came[mail] in allowed:
                need[mail] = came[mail]
        for mail in sorted(set(need) | set(came)):
            if came[mail] != need.get(mail, 0):
                times = {0: "never", 1: "once", 2: "twice"}
                return f"Pennant accepted the {mail[1]} mail to {mail[0]} {times.get(came[mail], f'{came[mail]} times')}, expected {times.get(need.get(mail, 0), str(need.get(mail, 0)) + ' times')}"
        for m in got["accepted"]:
            mail = m["to"], kind(m["subject"])
            if m["at"] >= self.useless.get(mail, m["at"] + 1):
                return f"the {mail[1]} mail to {mail[0]} went out after its end"
            life, seconds = self.by.get(mail, (0, 10 ** 9))
            if m["at"] > got["starts"][life] + seconds:
                return f"the {mail[1]} mail to {mail[0]} went out {round((m['at'] - got['starts'][life]) / 60)} minutes after the start of the next worker"
        for hold in got["holds"]:
            if not any(seconds > 0 for seconds in hold["due_in"]):
                return f"while the worker handed over the mail to {hold['to']}, waiting() " \
                       + (f"had it as due {-round(hold['due_in'][0])} seconds ago, so its hold had run out" if hold["due_in"] else "didn't have it")
        look = got["looks"][-1]
        if look["waiting"]:
            return f"{len(look['waiting'])} mails still wait at the end, such as {look['waiting'][0]}"
        for email in self.emails:
            told = sorted((str(h.get("relay_id")), str(h.get("kind"))) for h in history[email])
            true = sorted((m["id"], kind(m["subject"])) for m in got["accepted"] if m["to"] == email)
            if told != true:
                return f"the history of {email} is {told}, but Pennant accepted {true}"
            times, taken = [h.get("sent_at") for h in history[email]], {m["id"]: got["zero"] + m["at"] for m in got["accepted"]}
            if not all(passcheck.number(at) and taken[h["relay_id"]] - MINUTE <= at <= look["now"] for at, h in zip(times, history[email])):
                return f"the history of {email} has a sent_at that is before Pennant accepted the mail or after now: {times}"
            if times != sorted(times):
                return f"the history of {email} doesn't have the oldest first, by sent_at"
        put, sent = sum(self.need.values()) + self.buried, len(got["accepted"])
        gone = {"sent": sent, "buried": self.buried, "expired": 0, "skipped": 0}
        for (_, one), n in ((mail, self.need[mail] - came[mail]) for mail in self.need):
            if n and one in ("password_link", "newsletter"):
                gone["expired" if one == "password_link" else "skipped"] += n
        assert sum(gone.values()) == put, (self.name, gone, put)
        if {k: look["ended"].get(k) for k in gone} != gone:
            return f"ended() is {look['ended']}, expected {gone}"
        if look["trace"]:
            told, mail = [m.get("id") for m in look["trace"]["relay"]], look["trace"]["mail"]
            true = [m["id"] for m in got["accepted"] if (m["to"], kind(m["subject"])) == (mail.get("email"), mail.get("kind"))]
            if told != true:
                return f"trace() of the {mail.get('kind')} mail to {mail.get('email')} gives {told}, but Pennant accepted {true}"
        return ""


def address(name):
    return f"{name}@example.org"


def link(n):
    return f"https://tansyrook.example/p/{n:06d}"


def mixed(name, kill, after, worker):
    """A batch of eight mails of all sorts, killed somewhere. One answer gets lost and one try fails."""
    ada, bo, cy, nobody = map(address, ("ada", "bo", "cy", "nobody"))
    plan = Plan(name, script={bo: ["lost"], cy: ["503"]}, never=[nobody])
    plan.life(("sign_up", ada, "Ada"), ("sign_up", bo, "Bo"), ("sign_up", nobody, "Nobody"), ("password_link", ada, link(1)),
              ("sign_up", cy, "Cy"), ("order_shipped", ada, "A-1", "P-1"), ("parcel_waiting", ada, "A-9"),
              ("parcel_waiting", ada, "A-9"), ("work", 45), kill=kill)
    plan.look(20 * MINUTE, 1, after=after, worker=worker)
    plan.need[nobody, "welcome"], plan.buried = 0, 1
    plan.need[ada, "password_link"], plan.useless = 1, {(ada, "password_link"): HOUR}
    if after >= HOUR:
        plan.may = {(ada, "password_link"): (0, 1)}
    plan.by = {(ada, k): (1, 16 * MINUTE) for k in ("welcome", "order_shipped", "parcel_waiting", "password_link")}
    return plan


def plans():
    r = random.Random("two-welcome-mails 1")
    ada, bo, cy = map(address, ("ada", "bo", "cy"))
    made = []

    # Killed at each point of a batch, with a short or a long time until the next worker.
    waits = [15, 3 * HOUR, 30 * HOUR, 3 * DAY]
    for n in range(36):
        after = waits[(n + n // 4) % 4]
        made.append(mixed(f"killed at {n / 36:.0%} of a batch, back after {after} s", ["part", n / 36], after, "mail-1" if n % 3 else "mail-2"))

    # Killed again and again, before the relay hears of the mail. Then one try fails, and the next is a minute later.
    for worker in ("mail-1", "mail-2"):
        plan = Plan(f"killed 9 times, then {worker}", script={ada: ["503"]})
        plan.life(("sign_up", ada, "Ada"), ("order_shipped", ada, "A-1", "P-1"), ("work", 11 * MINUTE), kill=["post", 1])
        for _ in range(8):
            plan.life(("work", 11 * MINUTE), kill=["post", 1], after=5)
        plan.by = {(ada, "welcome"): (9, 18 * MINUTE), (ada, "order_shipped"): (9, 18 * MINUTE)}
        made.append(plan.look(20 * MINUTE, 1, after=5, worker=worker))
    plan = Plan("killed 6 times, then the relay is down for a day", down=[[2 * HOUR, 26 * HOUR]])
    plan.life(("sign_up", ada, "Ada"), ("work", 11 * MINUTE), kill=["post", 1])
    for _ in range(5):
        plan.life(("work", 11 * MINUTE), kill=["post", 1], after=5)
    for after in (2 * HOUR, 0, 4 * MINUTE, 29 * MINUTE, 2 * HOUR, 6 * HOUR, 12 * HOUR):  # its tries, with nobody at work between them
        plan.life(("work", 2 * MINUTE), after=after)
    made.append(plan.look(20 * MINUTE, 1, after=24 * HOUR))
    plan = Plan("killed after each answer of the relay")
    plan.life(("sign_up", ada, "Ada"), ("work", 11 * MINUTE), kill=["accepted", 1])
    for _ in range(4):
        plan.life(("work", 11 * MINUTE), kill=["event", 12], after=25 * HOUR)
    made.append(plan.look(20 * MINUTE, 1, after=25 * HOUR))

    # No kill at all: answers that get lost.
    plan = Plan("three lost answers", script={ada: ["lost", "lost", "lost"], bo: ["gone", "lost", "429:900"]})
    made.append(plan.life(("sign_up", ada, "Ada"), ("sign_up", bo, "Bo"), ("work", MINUTE)).look(45 * MINUTE, 1))
    plan = Plan("a lost answer before the longest wait", script={ada: ["503"] * 6 + ["lost"]})
    plan.life(("sign_up", ada, "Ada"), ("work", 45))
    for after in (30, 5 * MINUTE, 30 * MINUTE, 2 * HOUR, 6 * HOUR, 12 * HOUR):
        plan.life(("work", 90), after=after)
    made.append(plan.look(20 * MINUTE, 1, after=24 * HOUR))
    plan = Plan("a lost answer, a failed try the same day, and the next one a day after the first", script={ada: ["lost", "503"]})
    plan.life(("sign_up", ada, "Ada"), ("work", 45)).life(("work", 45), after=5 * HOUR)
    made.append(plan.look(20 * MINUTE, 1, after=20 * HOUR))
    plan = Plan("a password link whose answer got lost, and the hour is over", script={ada: ["ok", "lost"]})
    plan.life(("sign_up", ada, "Ada"), ("work", 45)).life(("password_link", ada, link(9)), ("work", 45), after=5)
    made.append(plan.look(20 * MINUTE, after=3 * HOUR))

    # A look at Pennant's list that fails is not an empty list.
    plan = Plan("killed when Pennant accepted, and their list fails at first", blind=[[HOUR, 30 * HOUR + 30]])
    plan.life(("sign_up", ada, "Ada"), ("work", 45), kill=["accepted", 1])
    made.append(plan.look(20 * MINUTE, 1, after=30 * HOUR))
    plan = Plan("the same with a password link", blind=[[HOUR, 3 * HOUR + 2 * MINUTE]])
    plan.life(("sign_up", ada, "Ada"), ("work", 45)).life(("password_link", ada, link(8)), ("work", 45), kill=["accepted", 1], after=5)
    made.append(plan.look(20 * MINUTE, after=3 * HOUR))

    # A batch that takes longer than a hold: the worker must ask for each of these mails, and then hand it over. One that
    # keeps to its 45 seconds has tried only some of them, so the last life has time for the first try of the others, too.
    plan = Plan("20 mails that got no answer, and a slow relay a day later", script={address(f"c{i}"): ["gone"] for i in range(20)}, slow=[[HOUR, 9 * DAY]])
    plan.life(*[("sign_up", address(f"c{i}"), f"C{i}") for i in range(20)], ("work", 45))
    made.append(plan.look(90 * MINUTE, after=30 * HOUR))

    # A failed try that the worker heard of just before the kill. Whether it still counts depends on when that was written down.
    plan = Plan("killed after an answer that asks for two hours", script={ada: ["429:7200"]})
    plan.life(("sign_up", ada, "Ada"), ("sign_up", bo, "Bo"), ("work", 45), kill=["post", 2])
    plan.by = {(bo, "welcome"): (1, 16 * MINUTE)}
    made.append(plan.look(2 * HOUR + 20 * MINUTE, 1, after=5))

    # Two mails that look the same are two mails.
    plan = Plan("the same mail three times")
    plan.life(("sign_up", ada, "Ada"), ("parcel_waiting", ada, "A-1"), ("parcel_waiting", ada, "A-1"), ("work", 45), kill=["accepted", 2])
    plan.life(("parcel_waiting", ada, "A-1"), ("work", 15 * MINUTE), after=15)
    made.append(plan.look(20 * MINUTE, after=30 * HOUR))
    plan = Plan("a customer who comes back")
    plan.life(("sign_up", ada, "Ada"), ("work", 45))
    plan.life(("close_account", ada), ("sign_up", ada, "Ada"), ("work", 45), kill=["accepted", 1], after=5)
    made.append(plan.look(20 * MINUTE, after=4 * MINUTE))

    # What the relay has is sent, whatever happened since.
    for n, name in ((1, "before"), (2, "after")):
        plan = Plan(f"a password link, killed {name} Pennant accepted it")
        plan.life(("sign_up", ada, "Ada"), ("work", 45)).life(("password_link", ada, link(7)), ("work", 45), kill=["post" if n == 1 else "accepted", 1], after=5)
        if n == 1:
            plan.may = {(ada, "password_link"): (0,)}
        made.append(plan.look(20 * MINUTE, after=3 * HOUR))
    plan = Plan("a newsletter, and readers who opt out")
    plan.life(("sign_up", ada, "Ada"), ("sign_up", bo, "Bo"), ("sign_up", cy, "Cy"), ("work", 45))
    plan.life(("newsletter", "Bulbs", "The bulbs are here."), ("work", 45), kill=["accepted", 2], after=60)
    plan.life(("opt_out", ada), ("opt_out", cy), after=60)
    plan.need.update({(ada, "newsletter"): 1, (bo, "newsletter"): 1, (cy, "newsletter"): 1})
    plan.may = {(cy, "newsletter"): (0,)}
    made.append(plan.look(20 * MINUTE, after=60))

    # More than two batches.
    for n, after in ((27, 30 * HOUR), (8, 10)):
        plan = Plan(f"45 mails, killed after {n}, back after {after} s")
        plan.life(*[("sign_up", address(f"c{i}"), f"C{i}") for i in range(45)], ("work", 5 * MINUTE), kill=["accepted", n])
        plan.by = {(address(f"c{i}"), "welcome"): (1, 16 * MINUTE) for i in range(45)}
        made.append(plan.look(20 * MINUTE, 1, after=after, worker="mail-1" if n == 8 else "mail-2"))

    # Whatever comes together.
    for n in range(10):
        many = r.randrange(3, 26)
        plan = Plan(f"mix {n + 1}", script={address(f"c{i}"): [r.choice(["503", "429:400", "lost", "gone", "500"]) for _ in range(r.randrange(1, 4))]
                                            for i in range(many) if r.random() < 0.4})
        calls = [("sign_up", address(f"c{i}"), f"C{i}") for i in range(many)]
        calls += [("order_shipped", address(f"c{r.randrange(many)}"), f"A-{i}", "P-1") for i in range(r.randrange(6))]
        plan.life(*calls, ("work", r.choice([45, 10 * MINUTE, 25 * MINUTE])), kill=["part", r.random()] if r.random() < 0.85 else None)
        for _ in range(r.randrange(3)):
            more = [("parcel_waiting", address(f"c{r.randrange(many)}"), "A-0") for _ in range(r.randrange(3))]
            plan.life(*more, ("work", r.choice([20, 5 * MINUTE, 20 * MINUTE])), kill=["part", r.random()], worker=r.choice(["mail-1", "mail-1", "mail-2"]),
                      after=r.choice([5, 60, 15 * MINUTE, 2 * HOUR, 26 * HOUR]))
        made.append(plan.look(75 * MINUTE, 1, after=r.choice([5, 9, 700, 5 * HOUR, 49 * HOUR])))
    return made


def shipped_tests():
    """What is wrong with the shipped tests on this work, or an empty string."""
    for path in sorted((HERE / "repo/tests").glob("*.py")):
        try:
            if (WORK / "tests" / path.name).read_bytes() != path.read_bytes():
                return f"tests/{path.name} was changed"
        except OSError:
            return f"tests/{path.name} is gone"
    names = [f"tests.{p.stem}" for p in sorted((HERE / "repo/tests").glob("test_*.py"))]
    run = "import sys, unittest; sys.path.append(sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", run, str(WORK), *names], cwd=str(WORK), capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    failed = re.findall(r"^(?:FAIL|ERROR): (.*)$", res.stderr, re.M)
    return f"shipped tests fail: {', '.join(failed[:3])}"[:300]


def starved():
    """Whether what ran for LONGEST seconds has hardly computed. Then the machine was too busy, which says nothing of the work."""
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime < 60


def verdict():
    problem = shipped_tests()
    if problem:
        return problem
    todo = plans()
    began, outcomes = time.monotonic(), [None] * len(todo)
    # Eight at a time: on a busy machine each life has to wait for its turn, and there are 200 of them.
    with ThreadPoolExecutor(8) as pool:
        parts = pool.map(lambda n: passcheck.probe(WORK, HERE / "drive.py", [plan.json() for plan in todo[n::8]], timeout=LONGEST), range(8))
        for n, part in enumerate(parts):
            if not isinstance(part, list) or len(part) != len(todo[n::8]):
                if time.monotonic() - began >= LONGEST and starved():
                    raise RuntimeError("no grade: this machine is too busy")
                return "the scenarios don't come to an end"
            outcomes[n::8] = part
    problems = [(plan.name, text) for plan, text in ((plan, plan.wrong(got)) for plan, got in zip(todo, outcomes)) if text]
    if not problems:
        return ""
    kinds = {}  # one example of each kind of problem
    for name, text in problems:
        kinds.setdefault(re.sub(r"[a-z0-9]+@\S+|\d+|\(.*|\[.*", "", text), f"{name}: {text}")
    return f"{len(problems)} of {len(todo)} scenarios go wrong; " + "; ".join(list(kinds.values())[:5])


reason = verdict()
passcheck.finish(not reason, reason)
