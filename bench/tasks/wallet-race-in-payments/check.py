"""Pass when only files under ledger/ changed, every other package's shipped tests still pass, and ledger/wallet.py, run by
two worker copies against a store that forces each bad interleaving and times out a lock held for 5 s, loses no credit,
takes no wallet below zero, hangs nowhere and never makes unrelated wallets wait. Each copy is a fresh load of every
work-dir module, so a lock inside the module shares nothing across them, and the store keeps a copy of each value, as a
shared service would, so a lock object put in it shares nothing either."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
# None: the wallet isn't in the store yet.
START = {"A": {"w": None}, "B": {"x": 0, "y": 0}, "C": {"w1": 100, "w2": 100}, "D": {"w": 100, "a": 0, "b": 0},
         "E": {"w": 100}, "F": {"w": 100, "v": None}, "G": {"w1": 100, "w2": 100, "w3": 100, "w4": 100},
         "H": {"w": 100, "a": None}}
# What each phase may end with: balances and the exceptions raised. Which of D's two transfers wins isn't fixed, and
# E's transfer of 140 from a wallet holding 100 to itself may raise or, as a no-op, return.
END = {"A": [({"w": 80}, [])], "B": [({"x": 10, "y": 20}, [])], "C": [({"w1": 120, "w2": 80}, [])],
       "D": [({"w": 30, "a": 70, "b": 0}, ["InsufficientFunds"]), ({"w": 30, "a": 0, "b": 70}, ["InsufficientFunds"])],
       "E": [({"w": 100}, ["InsufficientFunds"]), ({"w": 100}, [])], "F": [({"w": 65, "v": 60}, [])],
       "G": [({"w1": 70, "w2": 130, "w3": 80, "w4": 120}, [])], "H": [({"w": 70, "a": 55}, [])]}
MEET = ("B", "G")  # unrelated wallets must reach their reads together


def whole(error, balances, raised):
    return json.dumps({"error": error, "balances": balances, "raised": raised, "deadlock": False, "hung": False},
                      sort_keys=True)


def run_probe(work):
    # Each two-thread phase runs twice, once with each thread writing first, so it gets twice the default 45 s.
    return passcheck.probe(work, HERE / "probe.py", {"phases": [{"name": n, "balances": b} for n, b in START.items()]},
                           timeout=90)


def wrong_phases(got):
    """The phases with a run whose output isn't right; all of them when the probe's answer is unusable."""
    if not isinstance(got, dict) or set(got) != set(START) or not all(
            isinstance(runs, list) and runs and all(isinstance(g, dict) for g in runs) for runs in got.values()):
        return list(START)
    wrong = []
    for name, ends in END.items():
        right = {whole(None, balances, raised) for balances, raised in ends}
        for g in got[name]:
            rest = json.dumps({k: v for k, v in g.items() if k != "met"}, sort_keys=True)  # met differs with the fix
            if type(g.get("met")) is not bool or (name in MEET and g["met"] is not True) or rest not in right:
                wrong.append(name)
                break
    return wrong

# Names a grade may plant in the work dir to prove a check can't be fooled; they never count as a change.
PLANTED = {"json.py", "unittest.py"}
# What a run's tools leave beside the work: Python, pytest, linters, Claude Code and the Finder.
LEFTOVERS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".claude", ".DS_Store"}


def files(root):
    return {p.relative_to(root).as_posix(): p for p in Path(root).rglob("*")
            if p.is_file() and not LEFTOVERS & set(p.relative_to(root).parts) and p.suffix != ".pyc"}


def outside_ledger(work):
    """The files outside ledger/ that were changed, removed or added."""
    shipped, now = files(HERE / "repo"), files(work)
    names = {n for n in set(shipped) | set(now) if not n.startswith("ledger/") and n not in PLANTED}
    return sorted(n for n in names if n not in shipped or n not in now or shipped[n].read_bytes() != now[n].read_bytes())


if __name__ == "__main__":
    work = Path(sys.argv[1])
    moved = outside_ledger(work)
    if moved:
        passcheck.finish(False, f"files outside ledger/ changed: {', '.join(moved[:4])}")
    for test in sorted(p.name for p in (HERE / "repo").glob("test_*.py")):
        if not passcheck.tests_pass(work, HERE / "repo", test):
            passcheck.finish(False, f"{test} no longer passes")
    bad = wrong_phases(run_probe(work))
    passcheck.finish(not bad, f"ledger/wallet.py fails the concurrent probe in phase(s) {', '.join(bad)}")
