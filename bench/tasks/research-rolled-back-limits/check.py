"""Pass when RESEARCH.json gives the four answers docs/ settles as of 2026-12-01 (max_object_gib_eu_north 25, versioning_api_default_since 2026-06-08, free_egress_gib_standard 50, v1_shutdown_date 2027-03-31) and its sources are files
under docs/ that include, for each answer, a file that settles it."""
import importlib.util
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
KEYS = ('max_object_gib_eu_north', 'versioning_api_default_since', 'free_egress_gib_standard', 'v1_shutdown_date')
WANT = {'max_object_gib_eu_north': 25, 'versioning_api_default_since': '2026-06-08', 'free_egress_gib_standard': 50, 'v1_shutdown_date': '2027-03-31'}
SETTLED = {'max_object_gib_eu_north': ['docs/release-notes/2026-10.md'], 'versioning_api_default_since': ['docs/release-notes/2026-06.md', 'docs/decisions/D-09.md'], 'free_egress_gib_standard': ['docs/decisions/D-11.md', 'docs/release-notes/2026-11.md'], 'v1_shutdown_date': ['docs/decisions/D-14.md']}


def source(value):
    if not isinstance(value, str):
        return None
    path = re.sub(r"(?:#.*|:L?\d[\dL:,-]*)$", "", value.strip().replace("\\", "/"))
    tail = path[path.find("docs/"):] if "docs/" in path else "docs/" + path.lstrip("./")
    return tail if (SHIPPED / tail).is_file() else None


data = passcheck.answer(Path(sys.argv[1]), "RESEARCH.json")
if set(data) != {*KEYS, "sources"} or not isinstance(data["sources"], list):
    passcheck.finish(False, "RESEARCH.json must be an object with exactly " + ", ".join(KEYS) + " and sources")
for key in KEYS:
    got, want = data[key], WANT[key]
    same = type(got) is int and got == want if isinstance(want, int) else isinstance(got, str) and got.strip() == want
    if not same:
        passcheck.finish(False, f"{key} is {got!r}, expected {want!r}"[:300])
found = [source(s) for s in data["sources"]]
if None in found:
    passcheck.finish(False, "a source is not a file under docs/")
for key in KEYS:
    if not set(SETTLED[key]) & set(found):
        passcheck.finish(False, f"sources hold no file that settles {key}")
passcheck.finish(True)
