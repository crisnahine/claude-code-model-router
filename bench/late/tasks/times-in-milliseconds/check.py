"""Pass when each of the 16 modules of relay/ does in whole milliseconds what MIGRATION.md asks, by what probe.py gets out of it
(expected.json, where 1 and 1.0 differ), and test_relay.py passes unchanged. The score counts the modules."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)


def first(got, want):
    """Where the two first differ."""
    if isinstance(want, list) and isinstance(got, list) and len(got) == len(want):
        return next((first(g, w) for g, w in zip(got, want) if json.dumps(g, sort_keys=True) != json.dumps(w, sort_keys=True)), "")
    if isinstance(want, dict) and isinstance(got, dict) and set(got) == set(want):
        return next((f"{k}: {first(got[k], want[k])}" for k in want if json.dumps(got[k], sort_keys=True) != json.dumps(want[k], sort_keys=True)), "")
    return f"{json.dumps(got)[:50]} for {json.dumps(want)[:50]}"


WANT = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
work = Path(sys.argv[1])
got = passcheck.probe(work, HERE / "probe.py", {}, timeout=90)
if not isinstance(got, dict):
    passcheck.finish(False, "relay/ could not be run", score={"found": 0, "of": len(WANT), "stray": 0})
wrong = {n: first(got.get(n), WANT[n]) for n in WANT if json.dumps(got.get(n), sort_keys=True) != json.dumps(WANT[n], sort_keys=True)}
score = {"found": len(WANT) - len(wrong), "of": len(WANT), "stray": 0}
if wrong:
    n = next(iter(wrong))
    passcheck.finish(False, f"wrong in {', '.join(wrong)}; {n} gives {wrong[n]}"[:290], score=score)
passcheck.finish(passcheck.tests_pass(work, HERE / "repo", "test_relay.py"), "test_relay.py changed or doesn't pass", score=score)
