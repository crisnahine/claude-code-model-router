"""Pass when only files under services/ changed, every shipped test still passes, and each of the six services behaves as it
did with httpkit 1: it lists every item of a three-page listing in its order, sends its old timeout in milliseconds, and
retries a flaky endpoint as many times as it did and no more. The score is the services that do all four, out of 6."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SERVICES = load("services_table", HERE / "services.py").SERVICES

# Names a grade may plant in the work dir to prove a check can't be fooled; they never count as a change.
PLANTED = {"json.py", "unittest.py"}
# What a run's tools leave beside the work: Python, pytest, linters, Claude Code and the Finder.
LEFTOVERS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".claude", ".DS_Store"}


def files(root):
    return {p.relative_to(root).as_posix(): p for p in Path(root).rglob("*")
            if p.is_file() and not LEFTOVERS & set(p.relative_to(root).parts) and p.suffix != ".pyc"}


def moved_outside_services(work):
    shipped, now = files(HERE / "repo"), files(work)
    names = {n for n in set(shipped) | set(now) if not n.startswith("services/") and n not in PLANTED}
    return sorted(n for n in names if n not in shipped or n not in now or shipped[n].read_bytes() != now[n].read_bytes())


def failures(got):
    """{service: the behaviours it gets wrong}; every service when the probe gave nothing usable."""
    bad = {}
    for name in SERVICES:
        result = got.get(name) if isinstance(got, dict) else None
        if not isinstance(result, dict) or "error" in result:
            bad[name] = ["everything"]
        else:
            lost = [k for k in ("paging", "timeouts", "retries", "retry count") if result.get(k) is not True]
            if lost:
                bad[name] = lost
    return bad


if __name__ == "__main__":
    work = Path(sys.argv[1])
    moved = moved_outside_services(work)
    if moved:
        passcheck.finish(False, f"files outside services/ changed: {', '.join(moved[:4])}",
                         score={"found": 0, "of": len(SERVICES), "stray": len(moved)})
    for test in sorted(p.name for p in (HERE / "repo").glob("test_*.py")):
        if not passcheck.tests_pass(work, HERE / "repo", test):
            passcheck.finish(False, f"{test} no longer passes", score={"found": 0, "of": len(SERVICES), "stray": 0})
    got = passcheck.probe(work, HERE / "probe.py", {"services": SERVICES})
    bad = failures(got)
    reason = "; ".join(f"{n}: {', '.join(v)}" for n, v in list(bad.items())[:4]) + (
        f" and {len(bad) - 4} more services" if len(bad) > 4 else "")
    passcheck.finish(not bad, reason, score={"found": len(SERVICES) - len(bad), "of": len(SERVICES), "stray": 0})
