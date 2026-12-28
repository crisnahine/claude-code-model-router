import _thread
import importlib
import itertools
import json
import os
import sys
import threading
import zlib
from pathlib import Path

work = Path(sys.argv[1]).resolve()
sys.path.append(str(work))
sys.dont_write_bytecode = True
PREFIX = str(work) + os.sep
LOCK_WAIT = 5
JOIN_WAIT = 25
REAL_LOCK, REAL_RLOCK = threading.Lock, threading.RLock

EDGES = set()
MADE = {}  # line of the work dir: a count of the locks made there since fresh()
HELD = threading.local()  # labels of the tracked locks this thread holds, in order
STATE = {"armed": False, "barrier": None, "seconds": 0, "met": False, "deadlock": False, "only": None, "used": None}
SEEN = threading.local()
GUARD = _thread.allocate_lock()  # covers the two below
STOPPED = set()  # threads stopped at the barrier
WAITING = {}  # thread: the tracked lock it waits for


def label_of_caller():
    """The line of the work dir that made the lock, and which of the locks made there it is: one file can hold two locks
    that are never taken in both orders, and one line makes a lock for each queue."""
    frame = sys._getframe(2)
    while frame is not None:
        name = frame.f_code.co_filename
        if name.startswith(PREFIX) and os.path.basename(name) != "locks.py":
            line = f"{os.path.relpath(name, str(work))}:{frame.f_lineno}"
            n = next(MADE.setdefault(line, itertools.count(1)))
            return line if n == 1 else f"{line} (lock {n})"
        frame = frame.f_back
    return "?"


def rendezvous(label):
    if not STATE["armed"] or getattr(SEEN, "done", False) or STATE["only"] is not None and label not in STATE["only"]:
        return
    SEEN.done = True
    me = threading.get_ident()
    with GUARD:
        STOPPED.add(me)
        if any(lock.owner == me for lock in WAITING.values()):
            STATE["barrier"].abort()  # the other thread waits for a lock this one holds, so it can't come
    try:
        STATE["barrier"].wait(STATE["seconds"])
        STATE["met"] = True
    except threading.BrokenBarrierError:
        pass
    with GUARD:
        STOPPED.discard(me)


class Tracked:
    """A lock made by the work dir's code: records which locks a thread already held when it asked for this one and would
    have waited for good, makes each thread of a duel hold a lock before either goes on, and gives up on a wait that
    can't end."""

    def __init__(self, reentrant=False):
        self._lock = _thread.allocate_lock()
        self.reentrant, self.owner, self.count = reentrant, None, 0
        self.label = label_of_caller()

    def acquire(self, blocking=True, timeout=-1):
        me = threading.get_ident()
        if self.reentrant and self.owner == me:
            self.count += 1
            return True
        held = getattr(HELD, "labels", None)
        if held is None:
            held = HELD.labels = []
        for_good = blocking and (timeout is None or timeout < 0 or timeout > LOCK_WAIT)
        for label in held if for_good else ():
            if label != self.label:
                EDGES.add((label, self.label))
        if not self._lock.acquire(False):
            if not blocking:
                return False
            with GUARD:
                WAITING[me] = self
                if self.owner in STOPPED:
                    STATE["barrier"].abort()  # the holder waits at the barrier for a thread that is now stuck here
            wait = LOCK_WAIT if timeout is None or timeout < 0 else min(timeout, LOCK_WAIT)
            got = self._lock.acquire(True, wait)
            with GUARD:
                del WAITING[me]
            if not got:
                if for_good:
                    STATE["deadlock"] = True
                    raise TimeoutError(f"lock from {self.label} still held after {LOCK_WAIT} s")
                return False
        self.owner, self.count = me, 1
        held.append(self.label)
        if STATE["used"] is not None:
            STATE["used"].add(self.label)
        rendezvous(self.label)
        return True

    def release(self):
        if self.reentrant and self.count > 1:
            self.count -= 1
            return
        self.owner, self.count = None, 0
        held = getattr(HELD, "labels", [])
        if self.label in held:
            held.reverse()
            held.remove(self.label)
            held.reverse()
        self._lock.release()

    def locked(self):
        return self._lock.locked()

    def _is_owned(self):
        return self.owner == threading.get_ident()

    __enter__ = acquire

    def __exit__(self, *exc):
        self.release()


def lock_factory(real, reentrant):
    def make(*args, **kwargs):
        if sys._getframe(1).f_code.co_filename.startswith(PREFIX):
            return Tracked(reentrant)
        return real(*args, **kwargs)
    return make


threading.Lock = lock_factory(REAL_LOCK, False)
threading.RLock = lock_factory(REAL_RLOCK, True)


def fresh():
    """jobsched loaded again, with every other work-dir module dropped first, and a scheduler on queues a and b."""
    for key, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(PREFIX):
            del sys.modules[key]
    MADE.clear()
    importlib.invalidate_caches()
    package = importlib.import_module("jobsched")
    handlers = importlib.import_module("jobsched.handlers")
    return package.Scheduler(["a", "b"]), handlers


def own_locks(calls):
    """For each of two calls, the locks it takes and the other doesn't, run one after the other: for calls on two queues,
    what covers the work on each queue. A lock both take, such as one around the job ids, isn't among them."""
    used = []
    for call in calls:
        STATE["used"] = set()
        try:
            call()
        except BaseException:
            pass  # the duel runs the same call and reports what it raises
        used.append(STATE["used"])
    STATE["used"] = None
    return used[0] - used[1], used[1] - used[0]


def duel(calls, seconds, only=None):
    """Run each call on its own thread, released together, each stopped after its first lock, or its first one of `only`,
    until both are."""
    STATE.update(armed=True, barrier=threading.Barrier(2), seconds=seconds, met=False, deadlock=False, only=only)
    go, out, raised = threading.Event(), [None] * len(calls), []

    def worker(n, call):
        SEEN.done = False
        go.wait()
        try:
            out[n] = call()
        except BaseException as exc:
            raised.append(type(exc).__name__)

    threads = [threading.Thread(target=worker, args=(n, c), daemon=True) for n, c in enumerate(calls)]
    for t in threads:
        t.start()
    go.set()
    for t in threads:
        t.join(JOIN_WAIT)
    STATE["armed"] = False
    return {"returns": out, "raised": sorted(raised), "deadlock": STATE["deadlock"],
            "hung": any(t.is_alive() for t in threads), "met": STATE["met"]}


def jobs(s, *ids):
    return {str(i): [s.job(i)["state"], s.job(i)["tries"], s.job(i)["run_at"]] for i in ids}


def phase_qr():
    s, _ = fresh()
    s.register_worker("w1", 2, 0)
    s.register_worker("w2", 3, 0)
    s.submit("a", "noop", {}, 0)
    s.submit("a", "noop", {}, 0)
    s.claim("a", "w1", 0)
    s.claim("a", "w2", 0)
    s.heartbeat("w1", 100)
    got = duel([lambda: s.fail(1, "w1", "boom", 100), lambda: s.reap(100)], 5)
    got["state"] = {"jobs": jobs(s, 1, 2), "w1": s.worker_jobs("w1"), "w2": s.worker_jobs("w2"),
                    "entries": [[e["job"], e["state"], e["retried"]] for e in s.entries()]}
    return got


def phase_rl():
    s, _ = fresh()
    for name, rate in (("w1", 2), ("w2", 3), ("w3", 4)):
        s.register_worker(name, rate, 0)
    s.submit("a", "noop", {}, 0)
    s.claim("a", "w1", 0)
    s.fail(1, "w1", "boom", 0)
    s.claim("a", "w2", 2)
    s.complete(1, "w2", 3)
    s.register_worker("w2", 5, 3)
    got = duel([lambda: s.settle(4), lambda: s.unregister_worker("w3")], 5)
    got["state"] = {"jobs": jobs(s, 1), "w3": s.worker_jobs("w3"),
                    "entries": [[e["job"], e["state"], e["amount"], e["repriced"]] for e in s.entries()]}
    return got


def phase_ql():
    s, _ = fresh()
    s.register_worker("w1", 2, 0)
    s.submit("a", "noop", {}, 0)
    s.claim("a", "w1", 0)
    s.fail(1, "w1", "bad", 1, fatal=True)
    s.submit("a", "noop", {}, 10)
    for now in (10, 20):
        s.claim("a", "w1", now)
        s.fail(2, "w1", "boom", now + 1)
    s.claim("a", "w1", 30)
    got = duel([lambda: s.fail(2, "w1", "boom", 31), lambda: s.compact()], 5)
    got["state"] = {"jobs": jobs(s, 1, 2), "w1": s.worker_jobs("w1"),
                    "entries": [[e["job"], e["state"]] for e in s.entries()]}
    return got


def submit_calls():
    s, _ = fresh()
    return s, [lambda: s.submit("a", "noop", {}, 0), lambda: s.submit("b", "noop", {}, 0)]


def claim_calls():
    s, _ = fresh()
    s.register_worker("w1", 2, 0)
    s.register_worker("w2", 3, 0)
    s.submit("a", "noop", {}, 0)
    s.submit("b", "noop", {}, 0)
    return s, [lambda: (s.claim("a", "w1", 0) or {}).get("id"), lambda: (s.claim("b", "w2", 0) or {}).get("id")]


def meet_submit():
    own = own_locks(submit_calls()[1])
    s, calls = submit_calls()
    got = duel(calls, 10, own[0] | own[1])
    got["state"] = {"a": s.pending("a"), "b": s.pending("b")}
    return got


def meet_claim():
    own = own_locks(claim_calls()[1])
    s, calls = claim_calls()
    got = duel(calls, 10, own[0] | own[1])
    got["state"] = {"w1": s.worker_jobs("w1"), "w2": s.worker_jobs("w2")}
    return got


def sweep():
    """Every handler's sample on a job that already failed once, then the rest of the scheduler's work."""
    s, handlers = fresh()
    s.register_worker("w1", 2, 0)
    s.register_worker("w2", 3, 0)
    seen, now = {}, 0
    for kind in sorted(handlers.HANDLERS):
        job_id = s.submit("a", kind, handlers.HANDLERS[kind].SAMPLE, now)
        s.claim("a", "w1", now)
        s.fail(job_id, "w1", "again", now)
        now += 10
        got = s.run_one("a", "w2", now)
        digest = zlib.crc32(json.dumps(got[1], sort_keys=True).encode()) if got else None
        seen[kind] = [s.job(job_id)["state"], digest]
    s.settle(now)
    s.compact()
    s.reap(now + 100)
    return seen


def cycle(edges):
    """A list of labels that each hold-then-ask the next, round to the first, or None."""
    graph = {}
    for a, b in edges:
        graph.setdefault(a, set()).add(b)
    state = {}

    def visit(node, path):
        state[node] = 1
        for nxt in sorted(graph.get(node, ())):
            if state.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt] if nxt in path else [node, nxt]
            if nxt not in state:
                found = visit(nxt, path + [nxt])
                if found:
                    return found
        state[node] = 2
        return None
    for node in sorted(graph):
        if node not in state:
            found = visit(node, [node])
            if found:
                return found
    return None


out = {"phases": {"qr": phase_qr(), "rl": phase_rl(), "ql": phase_ql(), "meet-submit": meet_submit(),
                  "meet-claim": meet_claim()}}
out["sweep"] = sweep()
out["cycle"] = cycle(EDGES)
one, other = own_locks(submit_calls()[1])
out["across"] = min((e for e in EDGES if e[0] in one and e[1] in other or e[0] in other and e[1] in one), default=None)
# Written to the file descriptor and followed by _exit, so nothing the task code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, sort_keys=True) + "\n").encode())
os._exit(0)
