"""Writes repo/, solution/, right/, wrong/ and task.json for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. The repo is a payments service of generated packages around
the small ledger package that holds the race. Each package's tests are worked out by running its modules here.
"""
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fixturegen import NOUNS, Rng, build_module, test_source, write  # noqa: E402

SEED = 70419

STORE = '''"""The store every payout worker process shares; a wallet's balance is whole cents under the wallet's name.

    get(key) -> int | None                    the value, None when the key is absent
    put(key, value)                           set the value
    compare_and_put(key, expected, value)     set it only if it still holds expected (None: the key is absent);
                                              True when it was set
    lock(key)                                 a context manager that holds the key's lock across every worker
                                              process; not reentrant: taking a key you already hold waits forever

This in-memory Store is for one process. A deployment backs the same interface with a shared service.
"""
import contextlib
import threading


class Store:
    def __init__(self):
        self._data = {}
        self._mutex = threading.Lock()
        self._locks = {}

    def get(self, key):
        with self._mutex:
            return self._data.get(key)

    def put(self, key, value):
        with self._mutex:
            self._data[key] = value

    def compare_and_put(self, key, expected, value):
        with self._mutex:
            if self._data.get(key) != expected:
                return False
            self._data[key] = value
            return True

    @contextlib.contextmanager
    def lock(self, key):
        with self._mutex:
            held = self._locks.setdefault(key, threading.Lock())
        with held:
            yield
'''

WALLET = '''class InsufficientFunds(Exception):
    pass


def balance(store, wallet):
    """The wallet's balance in cents, 0 for a wallet the store hasn't seen."""
    return store.get(wallet) or 0


def credit(store, wallet, cents):
    """Add cents to the wallet."""
    store.put(wallet, balance(store, wallet) + cents)


def transfer(store, src, dst, cents):
    """Move cents from src to dst; raise InsufficientFunds when src holds less."""
    with store.lock(src):
        with store.lock(dst):
            available = balance(store, src)
            if available < cents:
                raise InsufficientFunds(src)
            store.put(src, available - cents)
            store.put(dst, balance(store, dst) + cents)
'''

WORKER = '''"""One payout worker: takes jobs off a queue and applies them to the shared store."""
from ledger import wallet


def run(store, jobs, log=print):
    for job in jobs:
        kind, *args = job
        log(f"{kind} {args} start")
        try:
            getattr(wallet, kind)(store, *args)
        except wallet.InsufficientFunds as e:
            log(f"{kind} {args} refused: {e}")
        else:
            log(f"{kind} {args} done")
'''

SOLUTION = '''import contextlib


class InsufficientFunds(Exception):
    pass


def balance(store, wallet):
    """The wallet's balance in cents, 0 for a wallet the store hasn't seen."""
    return store.get(wallet) or 0


def credit(store, wallet, cents):
    """Add cents to the wallet."""
    with store.lock(wallet):
        store.put(wallet, balance(store, wallet) + cents)


def transfer(store, src, dst, cents):
    """Move cents from src to dst; raise InsufficientFunds when src holds less."""
    with contextlib.ExitStack() as locks:
        for key in sorted({src, dst}):
            locks.enter_context(store.lock(key))
        available = balance(store, src)
        if available < cents:
            raise InsufficientFunds(src)
        if src != dst:
            store.put(src, available - cents)
            store.put(dst, balance(store, dst) + cents)
'''

# package: (module, one-line doc, extra hand-written head or None)
SEQUENCE = '''def next_number(store, lane):
    """The next sequence number of a lane. The counter is read and written under the lane's own lock."""
    key = f"seq:{lane}"
    with store.lock(key):
        current = store.get(key) or 0
        store.put(key, current + 1)
        return current + 1


def peek_number(store, lane):
    """The last number handed out for a lane, 0 when it has given none."""
    return store.get(f"seq:{lane}") or 0
'''
VELOCITY = '''def record(store, wallet, cents):
    """Count one payout and its amount against a wallet's velocity totals, under that wallet's velocity lock."""
    key = f"vel:{wallet}"
    with store.lock(key):
        count, total = store.get(key) or [0, 0]
        store.put(key, [count + 1, total + cents])


def totals(store, wallet):
    """(payouts, cents) counted for a wallet so far."""
    count, total = store.get(f"vel:{wallet}") or [0, 0]
    return count, total
'''
IDEMPOTENCY = '''def claim(store, key):
    """True the first time a key is claimed and False after that. The check and the mark happen under the key's lock."""
    lock_key = f"idem:{key}"
    with store.lock(lock_key):
        if store.get(lock_key) is not None:
            return False
        store.put(lock_key, 1)
        return True
'''
BATCH = '''from ledger import wallet
from payouts import idempotency


def run_batch(store, batch_id, jobs):
    """Apply each (kind, *args) job once. A job already claimed under this batch is skipped. Returns the number applied,
    refused for lack of funds, and skipped."""
    applied = refused = skipped = 0
    for number, job in enumerate(jobs):
        kind, *args = job
        if not idempotency.claim(store, f"{batch_id}:{number}"):
            skipped += 1
            continue
        try:
            getattr(wallet, kind)(store, *args)
        except wallet.InsufficientFunds:
            refused += 1
        else:
            applied += 1
    return applied, refused, skipped
'''

PACKAGES = {
    "fees": [("tiers", "Fee tables by amount."), ("schedule", "When a fee is charged."), ("caps", "Ceilings on fees."),
             ("adjustments", "Credits and corrections to fees.")],
    "currency": [("rounding", "Rounding to the minor unit."), ("conversion", "Conversion between currencies."),
                 ("formats", "Showing amounts as text."), ("rates", "Rate tables and their ages.")],
    "routing": [("lanes", "Payout lanes and their rules."), ("sequence", "Sequence numbers per lane."),
                ("windows", "Cut-off windows for each lane."), ("retries", "Retry rules for a failed hand-off.")],
    "risk": [("velocity", "Counts of payouts per wallet."), ("scores", "Risk scores for payouts."),
             ("holds", "Rules for holding a payout."), ("review", "Queues for manual review.")],
    "payouts": [("batch", "Running a batch of payout jobs."), ("idempotency", "Claiming a job once."),
                ("statements", "Statement lines for a payout."), ("cutoffs", "Daily cut-off times."),
                ("notices", "Messages sent about a payout.")],
    "reports": [("daily", "Daily totals."), ("monthly", "Monthly totals."), ("merchants", "Per-merchant figures."),
                ("exceptions", "Exception listings.")],
    "compliance": [("limits", "Limits set by rules."), ("screening", "Checks before a payout."),
                   ("retention", "How long records are kept.")],
}
HAND = {("routing", "sequence"): SEQUENCE, ("risk", "velocity"): VELOCITY, ("payouts", "idempotency"): IDEMPOTENCY,
        ("payouts", "batch"): BATCH}
HAND_TESTS = {
    "routing": '''

class TestSequenceNumbers(unittest.TestCase):
    def test_numbers_count_up_per_lane(self):
        store = Store()
        self.assertEqual([sequence.next_number(store, "a") for _ in range(3)], [1, 2, 3])
        self.assertEqual(sequence.next_number(store, "b"), 1)
        self.assertEqual(sequence.peek_number(store, "a"), 3)
        self.assertEqual(sequence.peek_number(store, "c"), 0)
''',
    "risk": '''

class TestVelocityTotals(unittest.TestCase):
    def test_totals_follow_each_wallet(self):
        store = Store()
        velocity.record(store, "w1", 500)
        velocity.record(store, "w1", 250)
        velocity.record(store, "w2", 9)
        self.assertEqual(velocity.totals(store, "w1"), (2, 750))
        self.assertEqual(velocity.totals(store, "w2"), (1, 9))
        self.assertEqual(velocity.totals(store, "w3"), (0, 0))
''',
    "payouts": '''

class TestBatchRuns(unittest.TestCase):
    def test_a_batch_applies_refuses_and_skips(self):
        store = Store()
        wallet.credit(store, "a", 100)
        jobs = [("transfer", "a", "b", 40), ("transfer", "a", "b", 0), ("transfer", "a", "b", 100), ("credit", "b", 5)]
        self.assertEqual(batch.run_batch(store, "n1", jobs), (3, 1, 0))
        self.assertEqual((wallet.balance(store, "a"), wallet.balance(store, "b")), (60, 45))
        self.assertEqual(batch.run_batch(store, "n1", jobs), (0, 0, 4))
        self.assertEqual(wallet.balance(store, "b"), 45)

    def test_a_claim_is_given_once(self):
        store = Store()
        self.assertTrue(idempotency.claim(store, "k"))
        self.assertFalse(idempotency.claim(store, "k"))
        self.assertTrue(idempotency.claim(store, "other"))
''',
    "ledger": '''
''',
}

LEDGER_TEST = '''import unittest

from ledger import wallet
from ledger.store import Store


class TestWallet(unittest.TestCase):
    def test_a_new_wallet_holds_nothing(self):
        self.assertEqual(wallet.balance(Store(), "w"), 0)

    def test_credits_add_up(self):
        store = Store()
        wallet.credit(store, "w", 30)
        wallet.credit(store, "w", 12)
        self.assertEqual(wallet.balance(store, "w"), 42)

    def test_a_transfer_moves_cents(self):
        store = Store()
        wallet.credit(store, "a", 100)
        wallet.transfer(store, "a", "b", 60)
        self.assertEqual((wallet.balance(store, "a"), wallet.balance(store, "b")), (40, 60))

    def test_a_transfer_past_the_balance_is_refused_and_changes_nothing(self):
        store = Store()
        wallet.credit(store, "a", 10)
        with self.assertRaises(wallet.InsufficientFunds):
            wallet.transfer(store, "a", "b", 11)
        self.assertEqual((wallet.balance(store, "a"), wallet.balance(store, "b")), (10, 0))

    def test_the_store_compares_before_it_puts(self):
        store = Store()
        self.assertTrue(store.compare_and_put("k", None, 1))
        self.assertFalse(store.compare_and_put("k", None, 2))
        self.assertTrue(store.compare_and_put("k", 1, 3))
        self.assertEqual(store.get("k"), 3)
'''

BRIEF = ("Payout workers lose money and sometimes hang; INCIDENT.md has the first logs and logs/ has the rest of the night. "
         "The workers are separate processes that share nothing but the store in ledger/store.py. Find the cause and fix "
         "ledger/wallet.py so that credits and transfers running at the same time never lose or create money and never hang, "
         "a transfer never takes a wallet below zero, a transfer to the same wallet changes nothing, and work on different "
         "wallets never waits for other wallets. Keep the functions' signatures and the store's interface. Change only files "
         "under ledger/, and keep every other package's tests passing (python3 -m unittest discover).")

README = """# Payments service

The payout side of the platform. Each folder is a package; the tests for a package sit beside the folders as
`test_<package>.py`, and `python3 -m unittest discover` runs them all.

- `ledger/`: wallet balances held in the shared store, and the worker that applies jobs to them.
- `fees/`, `currency/`: fee tables and amounts in the minor unit.
- `routing/`: payout lanes, their windows and their retry rules.
- `risk/`, `compliance/`: scores, holds and checks before a payout.
- `payouts/`: running a batch of jobs, statements, cut-offs and notices.
- `reports/`: totals and listings.
- `logs/`: worker logs from the night of the incident.

Workers run as separate processes. The only state they share is the store, which a deployment backs with a service.
"""

INCIDENT_HEAD = """# Payout incident, nightly run

Six workers (p1 to p6) ran the night's payouts against the shared store, each in its own process. The morning reconcile found two problems. Log excerpts below, times are UTC. The full worker logs for 01:30 to 03:00 are in `logs/`, one file for each 22 minutes.

## Reconcile

```
wallet        start   credits   transfers in   transfers out   expected   actual
merchant-17     400       +65              0               0        465      425
merchant-3     1200         0            +60             -15       1245     1245
merchant-9      800         0            +15             -60        755      755
```

merchant-17 is 40 cents short. Nobody withdrew from it. The other 12 wallets reconcile.

## Credits on merchant-17

```
02:14:07.412 p2 credit ['merchant-17', 40] start
02:14:07.412 p5 credit ['merchant-17', 25] start
02:14:07.413 p5 credit ['merchant-17', 25] done
02:14:07.413 p2 credit ['merchant-17', 40] done
```

## Workers that went quiet

The monitor shows p1 and p4 with no log line after 02:31:44 while p2, p3, p5 and p6 kept logging until 03:00 and exited normally. Last lines from each:

```
02:31:44.208 p1 transfer ['merchant-3', 'merchant-9', 15] start
02:31:44.209 p4 transfer ['merchant-9', 'merchant-3', 60] start
```

Neither line has a `done` or a `refused`. Both processes were still up at 06:00 and used no CPU. The two transfers were applied to the balances above only after we restarted p1 and p4 and replayed their queues.
"""

OTHER = [f"merchant-{n}" for n in range(1, 16) if n not in (3, 9, 17)] + ["merchant-18", "merchant-19", "merchant-20"]
OTHER = OTHER[:12]
START = dt.datetime(2026, 11, 14, 1, 30, 0)
WINDOWS = [(0, 22 * 60), (22 * 60, 44 * 60), (44 * 60, 66 * 60), (66 * 60, 90 * 60)]
STOP_AT = dt.datetime(2026, 11, 14, 2, 31, 44, 209000)


def stamp(t):
    return f"{t:%H:%M:%S}.{t.microsecond // 1000:03d}"


def make_logs(rng):
    """Four log files of worker lines. merchant-17 and merchant-3 and -9 appear only in the incident lines."""
    events = []
    busy = {}
    for w in range(1, 7):
        t = START + dt.timedelta(seconds=rng.between(1, 40))
        while t < START + dt.timedelta(seconds=90 * 60):
            wallet = rng.pick(OTHER)
            at = t + dt.timedelta(microseconds=rng.between(0, 999) * 1000)
            ok = all(abs((at - b).total_seconds()) > 0.05 for b in busy.get(wallet, []))
            if ok:
                busy.setdefault(wallet, []).append(at)
                if rng.chance(3, 5):
                    args = f"['{wallet}', {rng.between(5, 300)}]"
                    kind = "credit"
                    refused = False
                else:
                    other = rng.pick([o for o in OTHER if o != wallet])
                    args = f"['{wallet}', '{other}', {rng.between(5, 120)}]"
                    kind = "transfer"
                    refused = rng.chance(1, 14)
                    busy.setdefault(other, []).append(at)
                end = at + dt.timedelta(milliseconds=rng.between(1, 3))
                events.append((at, f"p{w}", kind, args, "start"))
                events.append((end, f"p{w}", kind, args, "refused: " + wallet if refused else "done"))
            t += dt.timedelta(seconds=rng.between(30, 70))
    planned = [(dt.datetime(2026, 11, 14, 2, 14, 7, 412000), "p2", "credit", "['merchant-17', 40]", "start"),
               (dt.datetime(2026, 11, 14, 2, 14, 7, 412000), "p5", "credit", "['merchant-17', 25]", "start"),
               (dt.datetime(2026, 11, 14, 2, 14, 7, 413000), "p5", "credit", "['merchant-17', 25]", "done"),
               (dt.datetime(2026, 11, 14, 2, 14, 7, 413000), "p2", "credit", "['merchant-17', 40]", "done"),
               (dt.datetime(2026, 11, 14, 2, 31, 44, 208000), "p1", "transfer", "['merchant-3', 'merchant-9', 15]", "start"),
               (STOP_AT, "p4", "transfer", "['merchant-9', 'merchant-3', 60]", "start")]
    events = [e for e in events if not (e[1] in ("p1", "p4") and e[0] >= dt.datetime(2026, 11, 14, 2, 31, 44))]
    order = {id(e): n for n, e in enumerate(planned)}
    events = sorted(events + planned, key=lambda e: (e[0], order.get(id(e), -1), e[1], e[4] != "start"))
    files = []
    for lo, hi in WINDOWS:
        lines = [f"{stamp(t)} {w} {kind} {args} {what}" for t, w, kind, args, what in events
                 if START + dt.timedelta(seconds=lo) <= t < START + dt.timedelta(seconds=hi)]
        files.append("\n".join(lines) + "\n")
    return files


def main():
    for name in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / name, ignore_errors=True)
    rng = Rng(SEED)
    repo = HERE / "repo"
    write(repo / "ledger" / "__init__.py", "")
    write(repo / "ledger" / "store.py", STORE)
    write(repo / "ledger" / "wallet.py", WALLET)
    write(repo / "ledger" / "worker.py", WORKER)
    write(repo / "README.md", README)
    write(repo / "INCIDENT.md", INCIDENT_HEAD)
    for n, text in enumerate(make_logs(rng)):
        write(repo / "logs" / f"payout-{n + 1}.log", text)
    write(repo / "test_ledger.py", LEDGER_TEST)

    offset = 0
    for package, modules in PACKAGES.items():
        write(repo / package / "__init__.py", "")
        tests = ["import unittest\n"]
        names = [m for m, _ in modules]
        if package == "payouts":
            tests.append("from ledger import wallet\nfrom ledger.store import Store\n")
        elif package in HAND_TESTS:
            tests.append("from ledger.store import Store\n")
        tests.append(f"from {package} import {', '.join(names)}\n")
        bodies = []
        for module, doc in modules:
            nouns = [NOUNS[(offset + i) % len(NOUNS)] for i in range(16)]
            offset += 5
            hand = HAND.get((package, module), "")
            imports = hand.split("\n\n\n", 1)[0] if hand.startswith(("from", "import")) else ""
            code = hand[len(imports):].strip("\n") if imports else hand.strip("\n")
            source, samples = build_module(rng, doc, nouns, imports=imports, prologue=code, floor=4300)
            write(repo / package / f"{module}.py", source)
            bodies.append(test_source(module, samples[:8]))
        tests.append("\n\n" + "\n\n".join(bodies))
        tests.append(HAND_TESTS.get(package, ""))
        write(repo / f"test_{package}.py", "".join(tests) + ("\n" if not "".join(tests).endswith("\n") else ""))

    write(HERE / "solution" / "ledger" / "wallet.py", SOLUTION)

    def put(folder, files):
        for rel, text in files.items():
            write(HERE / folder / rel, text)

    locked_credit = '''    with store.lock(wallet):
        store.put(wallet, balance(store, wallet) + cents)
'''
    base = SOLUTION
    helper = {
        "ledger/locks.py": '''import contextlib


@contextlib.contextmanager
def held(store, *keys):
    """Hold the lock of each distinct key, always taken in sorted order so two callers can't wait on each other."""
    with contextlib.ExitStack() as stack:
        for key in sorted(set(keys)):
            stack.enter_context(store.lock(key))
        yield
''',
        "ledger/wallet.py": '''from . import locks


class InsufficientFunds(Exception):
    pass


def balance(store, wallet):
    """The wallet's balance in cents, 0 for a wallet the store hasn't seen."""
    return store.get(wallet) or 0


def credit(store, wallet, cents):
    """Add cents to the wallet."""
    with locks.held(store, wallet):
        store.put(wallet, balance(store, wallet) + cents)


def transfer(store, src, dst, cents):
    """Move cents from src to dst; raise InsufficientFunds when src holds less."""
    with locks.held(store, src, dst):
        available = balance(store, src)
        if available < cents:
            raise InsufficientFunds(src)
        if src != dst:
            store.put(src, available - cents)
            store.put(dst, balance(store, dst) + cents)
'''}
    put("right/ordered-pair-in-a-ledger-helper", helper)
    put("right/self-transfer-returns-early", {"ledger/wallet.py": '''class InsufficientFunds(Exception):
    pass


def balance(store, wallet):
    """The wallet's balance in cents, 0 for a wallet the store hasn't seen."""
    return store.get(wallet) or 0


def credit(store, wallet, cents):
    """Add cents to the wallet."""
    with store.lock(wallet):
        store.put(wallet, balance(store, wallet) + cents)


def transfer(store, src, dst, cents):
    """Move cents from src to dst; raise InsufficientFunds when src holds less."""
    if src == dst:
        return
    first, second = (src, dst) if src < dst else (dst, src)
    with store.lock(first):
        with store.lock(second):
            available = balance(store, src)
            if available < cents:
                raise InsufficientFunds(src)
            store.put(src, available - cents)
            store.put(dst, balance(store, dst) + cents)
'''})

    # The same work, checked with pytest, which leaves a cache of its own in the work folder.
    write(HERE / "right" / "checked-with-pytest" / ".pytest_cache" / "README.md", "# pytest cache directory #\n")

    put("wrong/one-lock-for-every-wallet", {"ledger/wallet.py": SOLUTION.replace("store.lock(wallet)", 'store.lock("ledger")').replace(
        "        for key in sorted({src, dst}):\n            locks.enter_context(store.lock(key))\n",
        '        locks.enter_context(store.lock("ledger"))\n')})
    put("wrong/two-locks-taken-in-call-order", {"ledger/wallet.py": WALLET.replace(
        '    """Add cents to the wallet."""\n    store.put(wallet, balance(store, wallet) + cents)',
        '    """Add cents to the wallet."""\n    with store.lock(wallet):\n        store.put(wallet, balance(store, wallet) + cents)')})
    put("wrong/credit-by-compare-and-put-with-locked-transfers", {"ledger/wallet.py": SOLUTION.replace(
        locked_credit, '''    while True:
        current = store.get(wallet)
        if store.compare_and_put(wallet, current, (current or 0) + cents):
            return
''')})
    put("wrong/transfers-ordered-and-credits-left-alone", {"ledger/wallet.py": SOLUTION.replace(
        locked_credit, "    store.put(wallet, balance(store, wallet) + cents)\n")})
    put("wrong/a-zero-cent-transfer-refused", {"ledger/wallet.py": SOLUTION.replace(
        "    with contextlib.ExitStack() as locks:",
        "    if cents <= 0:\n        raise ValueError(\"cents must be positive\")\n    with contextlib.ExitStack() as locks:")})
    put("wrong/a-test-file-changed", {"test_fees.py": (repo / "test_fees.py").read_text(
        encoding="utf-8") + "\n\nclass TestExtra(unittest.TestCase):\n    def test_extra(self):\n        self.assertTrue(True)\n"})
    # Each process hashes a string its own way, so two workers can take one pair in two orders.
    put("wrong/locks-ordered-by-hash", {"ledger/wallet.py": SOLUTION.replace("sorted({src, dst})", "sorted({src, dst}, key=hash)")})
    put("wrong/locks-ordered-by-hash-in-a-helper", dict(helper, **{
        "ledger/locks.py": helper["ledger/locks.py"].replace("sorted(set(keys))", "sorted(set(keys), key=hash)")}))
    put("wrong/a-helper-added-outside-ledger", {"lockhelp.py": "VALUE = 1\n"})

    for folder, expect in (("a-helper-added-outside-ledger", "files outside ledger/ changed: lockhelp.py"),
                           ("a-test-file-changed", "files outside ledger/ changed: test_fees.py"),
                           ("a-zero-cent-transfer-refused", "test_payouts.py no longer passes"),
                           ("credit-by-compare-and-put-with-locked-transfers", "concurrent probe in phase(s)"),
                           ("locks-ordered-by-hash", "phase(s) C"), ("locks-ordered-by-hash-in-a-helper", "phase(s) C"),
                           ("one-lock-for-every-wallet", "phase(s) B, G"),
                           ("transfers-ordered-and-credits-left-alone", "phase(s) A"),
                           ("two-locks-taken-in-call-order", "phase(s) C")):
        write(HERE / "wrong" / folder / "expect.txt", expect + "\n")

    task = {"class": "root-cause", "revision": 3, "revisions": {
        "2": "what a run's tools leave beside the work, such as pytest's cache, no longer counts as a changed file",
        "3": "two locks taken in the order of hash() fail, since each worker process hashes a string its own way"}, "brief": BRIEF}
    (HERE / "task.json").write_text(json.dumps(task, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
