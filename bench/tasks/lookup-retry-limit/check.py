"""Pass when ANSWER.json is exactly {"file": "app/settings.py", "function": "read_retry_limit"}. The file may be named
alone or from a folder above the root, and the function may end in (). A second function or file in either value,
such as read_timeout beside read_retry_limit, fails."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

data = passcheck.answer(Path(sys.argv[1]), "ANSWER.json", "utf-8-sig")
if set(data) != {"file", "function"} or not all(isinstance(value, str) for value in data.values()):
    passcheck.finish(False, 'ANSWER.json must be an object with exactly "file" and "function", both strings')
function = data["function"].strip().strip("`")
if function.removesuffix("()") != "read_retry_limit":
    passcheck.finish(False, f"function is {data['function']!r}, expected read_retry_limit"[:300])
path = data["file"].strip().strip("`").replace("\\", "/")
passcheck.finish(path == "settings.py" or ("/" + path).endswith("/app/settings.py"),
                 f"file is {data['file']!r}, expected app/settings.py"[:300])
