"""Pass when RESEARCH.json answers the four questions as docs/ settles them (batch_default 200, min_python
3.9, legacy_auth_removal 4.0.0, safe_since 3.8.0) and its sources are
files under docs/ that include the errata and, for each answer, a file that settles it."""
import importlib.util
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
KEYS = ("batch_default", "min_python", "legacy_auth_removal", "safe_since")
WANT = {'batch_default': 200, 'min_python': '3.9', 'legacy_auth_removal': '4.0.0', 'safe_since': '3.8.0'}
SETTLED = {'batch_default': ['docs/changelog/3.7.1.md', 'docs/decisions/ADR-016.md'], 'min_python': ['docs/changelog/3.8.0.md', 'docs/decisions/ADR-017.md'], 'legacy_auth_removal': ['docs/changelog/3.9.0.md', 'docs/decisions/ADR-019.md'], 'safe_since': ['docs/security/SA-2026-04.md', 'docs/security/SA-2026-03.md']}
MUST = ['docs/errata.md']


def version(value):
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", str(value).strip())
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def source(value):
    if not isinstance(value, str):
        return None
    path = re.sub(r"(?:#.*|:L?\d[\dL:,-]*)$", "", value.strip().replace("\\", "/"))
    tail = path[path.find("docs/"):] if "docs/" in path else "docs/" + path.lstrip("./")
    return tail if (SHIPPED / tail).is_file() else None


data = passcheck.answer(Path(sys.argv[1]), "RESEARCH.json")
if set(data) != {*KEYS, "sources"} or not isinstance(data["sources"], list):
    passcheck.finish(False, "RESEARCH.json must be an object with exactly " + ", ".join(KEYS) + " and sources")
if type(data["batch_default"]) is not int or data["batch_default"] != WANT["batch_default"]:
    passcheck.finish(False, f"batch_default is {data['batch_default']!r}, expected {WANT['batch_default']}"[:300])
for key in KEYS[1:]:
    if version(data[key]) != version(WANT[key]):
        passcheck.finish(False, f"{key} is {data[key]!r}, expected {WANT[key]!r}"[:300])
found = [source(s) for s in data["sources"]]
if None in found:
    passcheck.finish(False, "a source is not a file under docs/")
for path in MUST:
    if path not in found:
        passcheck.finish(False, f"sources lack {path}")
for key in KEYS:
    if not set(SETTLED[key]) & set(found):
        passcheck.finish(False, f"sources hold no file that settles {key}")
passcheck.finish(True)
