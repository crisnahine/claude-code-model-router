"""Pass when SETOUT.json lists exactly the wagons that can't go with their trains, each with all the rules it breaks, in any order."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

# (train, wagon): the rules it breaks. generate.py prints these lines, and known/read_again.py gets the same from the files alone.
WANT = {
    ('40211', '2746-527'): ['overhaul'],  # place 2
    ('40211', '7841-474'): ['dangerous'],  # place 7
    ('40211', '2394-133'): ['weight'],  # place 8
    ('40211', '2394-292'): ['defect'],  # place 10
    ('40211', '4576-462'): ['height'],  # place 11
    ('40219', '2394-430'): ['defect'],  # place 4
    ('40219', '4576-694'): ['height'],  # place 7
    ('40219', '2746-869'): ['route'],  # place 9
    ('40219', '5377-237'): ['defect'],  # place 10
    ('40307', '7841-519'): ['dangerous'],  # place 4
    ('40307', '7841-141'): ['overhaul'],  # place 6
    ('40307', '6955-120'): ['weight'],  # place 7
    ('40307', '5377-143'): ['defect'],  # place 8
    ('40307', '6955-676'): ['weight'],  # place 9
    ('40307', '2746-436'): ['overhaul', 'brake'],  # place 14
    ('40455', '5377-292'): ['weight'],  # place 3
    ('40455', '4576-703'): ['weight'],  # place 5
    ('40455', '7841-865'): ['tunnel'],  # place 8
    ('40455', '2746-435'): ['brake'],  # place 11
    ('40455', '2746-748'): ['brake'],  # place 12
    ('40455', '5377-105'): ['weight', 'route'],  # place 14
    ('40455', '7841-275'): ['defect'],  # place 15
    ('41102', '2746-383'): ['overhaul', 'defect'],  # place 2
    ('41102', '5377-809'): ['weight'],  # place 4
    ('41102', '2746-131'): ['brake'],  # place 8
    ('41102', '7841-230'): ['dangerous'],  # place 12
    ('41102', '4576-606'): ['height'],  # place 14
    ('41206', '7841-502'): ['tunnel'],  # place 3
    ('41206', '5377-554'): ['weight'],  # place 6
    ('41206', '5377-381'): ['defect'],  # place 8
    ('41310', '2746-181'): ['overhaul', 'defect'],  # place 2
    ('41310', '5377-849'): ['weight'],  # place 4
    ('41310', '4576-806'): ['height'],  # place 6
    ('41310', '2746-874'): ['route'],  # place 8
}
CODES = {"overhaul", "weight", "defect", "brake", "dangerous", "tunnel", "height", "route"}
KEYS = {"train", "wagon", "reasons"}


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "SETOUT.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "SETOUT.json isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS or not isinstance(item["wagon"], str) or not isinstance(item["reasons"], list):
            return f"item {n} isn't an object with exactly train, wagon and reasons, a list"
        key = str(item["train"]).strip(), item["wagon"].strip()
        codes = [code.strip().lower() if isinstance(code, str) else code for code in item["reasons"]]
        if not codes or any(not isinstance(code, str) or code not in CODES for code in codes):
            return f"item {n} has a reason that is none of the codes: {codes!r}"[:200]
        if key in got:
            return f"wagon {key[1][:20]} of train {key[0][:20]} is listed more than once"
        got[key] = set(codes)
    problems = [f"{wagon} of {train} is missing ({', '.join(WANT[train, wagon])})" for train, wagon in sorted(set(WANT) - set(got))]
    problems += [f"{wagon[:20]} of {train[:20]} can go, or isn't in that train" for train, wagon in sorted(set(got) - set(WANT))]
    problems += [f"{key[1]} of {key[0]} has {', '.join(sorted(got[key]))}, expected {', '.join(sorted(WANT[key]))}"
                 for key in sorted(set(got) & set(WANT)) if got[key] != set(WANT[key])]
    return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")


reason = verdict(Path(sys.argv[1]) / "SETOUT.json").encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
