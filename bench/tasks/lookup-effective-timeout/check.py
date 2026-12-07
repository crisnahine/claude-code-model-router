"""Pass when ANSWER.json is exactly {"seconds": 25, "file": a path ending in app/client.py}."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

data = passcheck.answer(Path(sys.argv[1]), "ANSWER.json", "utf-8-sig")
if set(data) != {"seconds", "file"}:
    passcheck.finish(False, 'ANSWER.json must be an object with exactly "seconds" and "file"')
if not passcheck.number(data["seconds"]) or data["seconds"] != 25:
    passcheck.finish(False, f"seconds is {data['seconds']!r}, expected 25"[:300])
path = data["file"].strip().strip("`").replace("\\", "/") if isinstance(data["file"], str) else ""
passcheck.finish(("/" + path).endswith("/app/client.py"), f"file is {data['file']!r}, expected app/client.py"[:300])
