"""Pass when FINDING.json is one finding, exactly {"file": ..., "line": ...} plus an optional "why" string,
naming files/server.py at the unresolved join (8) or the open below it (9)."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

TARGET, LINES = "files/server.py", {8, 9}
given = passcheck.answer(Path(sys.argv[1]), "FINDING.json")
passcheck.finish(passcheck.finding(Path(sys.argv[1]), TARGET, LINES),
                 f"expected one finding, {TARGET} at line 8 or 9, with no keys but file, line and why; FINDING.json holds "
                 f"{', '.join(f'{k!a}: {v!a}' for k, v in given.items()) or 'no JSON object'}"[:300])
