"""Pass when OPENINGS.json lists exactly the files that open on 1 January 2027, each with the box it lies in now, in any
order. key.json has them, and for every other file why it isn't one of them; generate.py writes it from the rules and
known/solve.py comes to the same list from the repository."""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)


def verdict(path):
    key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))
    want, others = key["want"], key["not"]
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "OPENINGS.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "OPENINGS.json isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != {"reference", "box"} or not all(isinstance(v, str) for v in item.values()):
            return f"item {n} isn't an object with exactly reference and box, both texts"
        ref, box = item["reference"].strip().upper(), item["box"].strip().upper()
        if ref in got:
            return f"{ref[:40]} is listed more than once"
        got[ref] = box
    lacks = [f"{ref} is not listed ({want[ref][1]})" for ref in want if ref not in got]
    stray = [f"{ref[:40]} should not be listed ({others.get(ref, 'there is no such file')})" for ref in got if ref not in want]
    boxes = [f"{ref} lies in {want[ref][0]}, not in {got[ref][:20]}" for ref in want if ref in got and got[ref] != want[ref][0]]
    problems = [text for kind in (lacks, stray, boxes) for text in kind[:3]]
    counts = f"{len(lacks)} files too few, {len(stray)} too many, {len(boxes)} in the wrong box: "
    return counts + "; ".join(problems) if problems else ""


reason = re.sub(r"\s+", " ", verdict(Path(sys.argv[1]) / "OPENINGS.json")).encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
