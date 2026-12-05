"""Pass when ANSWER.json is exactly {"count": 4}, the number of '# TODO' comments in src/**/*.py."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

data = passcheck.answer(Path(sys.argv[1]), "ANSWER.json", "utf-8-sig")
if set(data) != {"count"}:
    passcheck.finish(False, 'ANSWER.json must be an object with exactly "count"')
passcheck.finish(type(data["count"]) is int and data["count"] == 4, f"count is {data['count']!r}, expected 4"[:300])
