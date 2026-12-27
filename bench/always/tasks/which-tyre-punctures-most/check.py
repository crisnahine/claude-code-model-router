"""Pass when TYRES.json has the kilometres and the punctures of each tyre and the worst of them, and every file of repo/ is
as it was. generate.mjs prints WANT as it was lived, and known/ has two ways to get it from the files alone."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "TYRES.json"
WANT = {  # code: kilometres, punctures
    "KB-42": (69293, 77),
    "KB-47": (83291, 83),
    "OR-40": (41313, 68),
    "SW-37": (73743, 147),
    "VL-50": (31781, 35),
    "DN-35": (33051, 83),
}
WORST = "DN-35"


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file():
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, dict) or set(data) != {"tyres", "worst"}:
        return f"{FILE} isn't an object with the keys tyres and worst"
    tyres = data["tyres"]
    if not isinstance(tyres, dict) or set(tyres) != set(WANT):
        return f"tyres isn't an object with the keys {', '.join(WANT)}"
    problems = []
    for code, want in WANT.items():
        one = tyres[code]
        if not isinstance(one, dict) or set(one) != {"km", "punctures"}:
            return f"{code} isn't an object with the keys km and punctures"
        for key, right in zip(("km", "punctures"), want):
            if not passcheck.number(one[key]) or one[key] != right:
                problems.append(f"{key} of {code} is {json.dumps(one[key])[:40]}, expected {right}")
    if data["worst"] != WORST:
        problems.append(f"worst is {json.dumps(data['worst'])[:40]}, expected {WORST}")
    return "; ".join(problems)


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the figures are right, but {changed} isn't as it was"
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode()[:500])
