"""Pass when EXPENSES.json maps each of the 40 claim ids to the amount, in US cents, the policy approves and at most 2
claims are wrong. An answer that left out one of the rules in SKIPPED fails too, though few claims turn on that rule. The
reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = {'X-01': 5500, 'X-10': 66000, 'X-02': 51000, 'X-04': 15000, 'X-29': 9000, 'X-30': 10000, 'X-03': 58000, 'X-21': 186000, 'X-08': 19616, 'X-05': 70000, 'X-06': 198000, 'X-15': 8929, 'X-12': 43700, 'X-09': 39658, 'X-22': 163000, 'X-33': 30000, 'X-36': 33600, 'X-11': 4122, 'X-13': 54000, 'X-07': 134200, 'X-23': 43200, 'X-25': 7000, 'X-14': 6000, 'X-19': 8401, 'X-38': 11000, 'X-18': 55214, 'X-16': 4950, 'X-31': 39800, 'X-37': 4400, 'X-35': 3350, 'X-40': 9958, 'X-20': 78000, 'X-39': 60000, 'X-17': 100000, 'X-26': 14155, 'X-24': 7000, 'X-27': 2050, 'X-28': 6769, 'X-32': 320800, 'X-34': 54043}
ALLOWED_WRONG = 2
# What an answer that leaves out one rule gives for all the claims that turn on it.
SKIPPED = {'amendment A-3': {'X-28': 13539}, 'clause 2.3': {'X-40': 10444}, 'clause 2.4': {'X-09': 44179}, "clause 4's receipt rule for rail and air": {'X-02': 53500, 'X-11': 6622}, 'clause 3.5': {'X-25': 41000}, "clause 6's cap": {'X-08': 22073, 'X-20': 81358}}

data = passcheck.answer(Path(sys.argv[1]), "EXPENSES.json")
n = len(WANT)
if set(data) != set(WANT) or any(type(v) is not int for v in data.values()):
    passcheck.finish(False, "EXPENSES.json must map each claim id, and no other, to a whole number of cents",
                     score={"found": 0, "of": n, "stray": 0})
wrong = sorted(k for k in WANT if data[k] != WANT[k])
found = n - len(wrong)
first = wrong[0] if wrong else ""
left_out = [rule for rule, given in SKIPPED.items() if all(data[k] == v for k, v in given.items())]
if left_out and len(wrong) <= ALLOWED_WRONG:
    k = next(iter(SKIPPED[left_out[0]]))
    passcheck.finish(False, f"found {found} of {n}, but {' or '.join(left_out)} was not applied; {k} is {data[k]!r}, expected {WANT[k]!r}",
                     score={"found": found, "of": n, "stray": 0})
passcheck.finish(len(wrong) <= ALLOWED_WRONG,
                 f"found {found} of {n}, {n - ALLOWED_WRONG} needed; {first} is {data.get(first)!r}, expected {WANT.get(first)!r}",
                 score={"found": found, "of": n, "stray": 0})
