import contextlib
import importlib.util
import json
import os
import sys
import threading
import time
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

work = str(Path(sys.argv[1]))
passcheck.use_work(Path(work))
payload = json.load(sys.stdin)
PREFIX = work + os.sep
LOCK_WAIT = 5
JOIN_WAIT = 20

# name: (call the barrier waits on, seconds it waits, one list of calls per thread). "get:a" is a get of the key a.
# A lock held while its holder waits at the barrier is let go as soon as another thread blocks on it, so the seconds
# only bound a wait for a thread that never comes. Past the barrier one thread, the lead, writes first; each phase runs
# once with each thread as the lead, so no outcome rests on which thread the scheduler wakes first.
PLANS = {
    "A": ("get", 5, [[("credit", "w", 30)], [("credit", "w", 50)]]),
    "B": ("get", 10, [[("credit", "x", 10)], [("credit", "y", 20)]]),
    "C": ("lock", 5, [[("transfer", "w1", "w2", 30)], [("transfer", "w2", "w1", 50)]]),
    "D": ("get", 5, [[("transfer", "w", "a", 70)], [("transfer", "w", "b", 70)]]),
    "E": (None, 0, [[("transfer", "w", "w", 40), ("transfer", "w", "w", 140), ("transfer", "w", "w", 100)]]),
    "F": ("get", 5, [[("transfer", "w", "v", 60)], [("credit", "w", 25)]]),
    "G": ("get", 10, [[("transfer", "w1", "w2", 30)], [("transfer", "w3", "w4", 20)]]),
    "H": ("get:a", 5, [[("transfer", "w", "a", 30)], [("credit", "a", 25)]]),
}


def wire(value):
    """What crosses the store: a copy, as a deployment's shared service gives, so no object is shared through it."""
    return json.loads(json.dumps(value))


class Store:
    # Slots, so work-dir code can't hang a shared lock on the store itself.
    __slots__ = ("data", "mutex", "locks", "kind", "seconds", "barrier", "seen", "met", "deadlock", "lead", "turn")

    def __init__(self, balances, kind, seconds, lead):
        self.data = {k: v for k, v in balances.items() if v is not None}  # None: the key starts absent
        self.mutex = threading.Lock()
        self.locks = {}
        self.kind, self.seconds = kind, seconds
        self.barrier = threading.Barrier(2)
        self.seen = threading.local()
        self.met = self.deadlock = False
        self.lead = lead
        self.turn = threading.Event()  # set once the lead has written, blocked on a lock or finished

    def rendezvous(self, kind, key):
        if self.kind not in (kind, f"{kind}:{key}") or getattr(self.seen, "done", False):
            return
        self.seen.done = True
        try:
            self.barrier.wait(self.seconds)
            self.met = True
        except threading.BrokenBarrierError:
            return
        if getattr(self.seen, "index", None) == self.lead:
            self.seen.leading = True
        else:
            self.turn.wait(self.seconds)

    def wrote(self):
        if getattr(self.seen, "leading", False):
            self.seen.leading = False
            self.turn.set()

    def get(self, key):
        with self.mutex:
            value = self.data.get(key)
        self.rendezvous("get", key)  # the read is done, the caller doesn't have it yet
        return wire(value)

    def put(self, key, value):
        value = wire(value)
        with self.mutex:
            self.data[key] = value
        self.wrote()

    def compare_and_put(self, key, expected, value):
        value = wire(value)
        with self.mutex:
            done = self.data.get(key) == expected
            if done:
                self.data[key] = value
        self.wrote()
        return done

    @contextlib.contextmanager
    def lock(self, key):
        with self.mutex:
            held = self.locks.setdefault(key, threading.Lock())
        if not held.acquire(blocking=False):
            # The holder may be waiting at the barrier, or for its turn, on a thread that is now stuck here.
            self.barrier.abort()
            self.turn.set()
            if not held.acquire(timeout=LOCK_WAIT):
                self.deadlock = True
                raise TimeoutError(f"lock {key!r} still held after {LOCK_WAIT} s")
        try:
            self.rendezvous("lock", key)
            yield
        finally:
            held.release()


def fresh_copy(name, sign):
    """ledger/wallet.py loaded again, with every other work-dir module dropped first so its helpers load again too. The two
    copies stand for two processes, so what hash() and id() give in one sorts the other way round in the other."""
    for key, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(PREFIX):
            del sys.modules[key]
    spec = importlib.util.spec_from_file_location(name, Path(work) / "ledger" / "wallet.py")
    module = importlib.util.module_from_spec(spec)
    module.__package__ = "ledger"  # a relative import in the file still works
    sys.modules[name] = module
    spec.loader.exec_module(module)
    for loaded in list(sys.modules.values()):
        if str(getattr(loaded, "__file__", None) or "").startswith(PREFIX):
            vars(loaded).setdefault("hash", lambda value: sign * hash(value))
            vars(loaded).setdefault("id", lambda value: sign * id(value))
    return module


def run(name, balances, copies, lead):
    kind, seconds, plans = PLANS[name]
    store = Store(balances, kind, seconds, lead)
    raised = []
    go = threading.Event()

    def worker(index, calls):
        store.seen.index = index
        go.wait()
        for fn, *args in calls:
            try:
                getattr(copies[index], fn)(store, *args)
            except BaseException as e:
                raised.append(type(e).__name__)
        store.turn.set()

    threads = [threading.Thread(target=worker, args=(i, calls), daemon=True) for i, calls in enumerate(plans)]
    for t in threads:
        t.start()
    go.set()  # no thread starts its calls before every thread exists
    deadline = time.monotonic() + JOIN_WAIT
    for t in threads:
        t.join(max(0, deadline - time.monotonic()))
    return {"error": None, "balances": {k: store.data.get(k) for k in balances}, "raised": sorted(raised),
            "deadlock": store.deadlock, "met": store.met, "hung": any(t.is_alive() for t in threads)}


out = {}
try:
    copies = [fresh_copy("wallet_1", 1), fresh_copy("wallet_2", -1)]
    failure = None
except BaseException as e:
    copies, failure = None, f"{type(e).__name__}: {e}"
stuck = False
for phase in payload["phases"]:
    runs = out[phase["name"]] = []
    for lead in range(len(PLANS[phase["name"]][2]) if phase["name"] in PLANS else 1):
        try:
            if failure or stuck:
                raise RuntimeError(failure or "not run after a phase that never ended")
            runs.append(run(phase["name"], phase["balances"], copies, lead))
            stuck = runs[-1]["hung"]
        except BaseException as e:
            runs.append({"error": f"{type(e).__name__}: {e}", "balances": None, "raised": [], "deadlock": False,
                         "met": False, "hung": False})
# Written to the file descriptor and followed by _exit, so nothing the task code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out) + "\n").encode())
os._exit(0)
