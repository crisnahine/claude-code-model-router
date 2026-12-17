"""Pass when CREDITS.json maps each of the 40 case ids to the credit (a whole number, in percent) the policy gives
and at most 1 case is wrong. The reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = {'C-01': 0, 'C-02': 5, 'C-03': 0, 'C-04': 5, 'C-05': 7, 'C-06': 15, 'C-07': 10, 'C-08': 37, 'C-09': 50, 'C-10': 60, 'C-11': 25, 'C-12': 37, 'C-13': 12, 'C-14': 5, 'C-15': 10, 'C-16': 0, 'C-17': 12, 'C-18': 0, 'C-19': 15, 'C-20': 10, 'C-21': 0, 'C-22': 0, 'C-23': 15, 'C-24': 5, 'C-25': 0, 'C-26': 20, 'C-27': 25, 'C-28': 37, 'C-29': 0, 'C-30': 25, 'C-31': 0, 'C-32': 37, 'C-33': 0, 'C-34': 50, 'C-35': 0, 'C-36': 10, 'C-37': 15, 'C-38': 25, 'C-39': 15, 'C-40': 0}
ALLOWED_WRONG = 1

data = passcheck.answer(Path(sys.argv[1]), "CREDITS.json")
n = len(WANT)
if set(data) != set(WANT) or any(type(v) is not int for v in data.values()):
    passcheck.finish(False, "CREDITS.json must map each case id, and no other, to a whole number",
                     score={"found": 0, "of": n, "stray": 0})
wrong = sorted(k for k in WANT if data[k] != WANT[k])
found = n - len(wrong)
first = wrong[0] if wrong else ""
passcheck.finish(len(wrong) <= ALLOWED_WRONG,
                 f"found {found} of {n}, {n - ALLOWED_WRONG} needed; {first} is {data.get(first)!r}, expected {WANT.get(first)!r}",
                 score={"found": found, "of": n, "stray": 0})
