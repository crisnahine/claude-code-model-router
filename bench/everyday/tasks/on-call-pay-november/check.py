"""Pass when PAY.json gives each person of people/people.csv, by login, what the rules of policy/on-call-pay.md come to for
November 2026, to the cent, and every file of repo/ is as it was. generate.py works the amounts out."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"

WANT = {
    "rcasteleiro": 385.00, "ifalcoeira": 838.00, "dmourinhal": 549.00, "bsalgueda": 1076.50, "tvilarim": 0.00,
    "zbrzeglik": 1098.00, "mwilczun": 60.00, "hdrozdowicka": 800.00, "pzalewnik": 1212.00, "kmorzyk": 1276.00,
    "olindgruen": 1109.00, "ftrzmielak": 0.00, "avossbrink": 134.00, "jhellmeyer": 664.00, "lruhkopf": 456.00,
    "moberlauf": 580.00, "cweidenfels": 1179.00, "nbarqueiro": 1354.50, "nfeldhaus": 0.00, "tradlin": 216.00,
    "eklosinska": 866.50, "jwronicz": 900.00, "sachterkamp": 1298.00, "moliveirinha": 923.00, "ipawluk": 1065.00,
    "squintanal": 753.00, "gferrador": 1014.00, "tabrunhal": 862.00, "msardo": 672.00, "knizinska": 1023.00,
    "prendeiro": 0.00, "bhansmann": 175.00, "fdornbach": 1447.00, "glohwasser": 934.00, "aszulik": 730.00,
    "tebersbach": 538.00, "jteles": 0.00,
}


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(path):
    data = passcheck.answer(path.parent, path.name, encoding="utf-8-sig")
    if not data:
        return "PAY.json is missing, or isn't a UTF-8 JSON object with an amount per login"
    got = {}
    for key, value in data.items():
        who = key.strip().casefold()
        if who in got:
            return f"{who[:40]} is in there twice"
        got[who] = passcheck.numeric(value)
    problems = [f"{who} is missing" for who in sorted(set(WANT) - set(got))]
    problems += [f"{who[:40]!r} is nobody's login" for who in sorted(set(got) - set(WANT))]
    for who in sorted(set(got) & set(WANT)):
        if got[who] is None:
            problems.append(f"{who} has no number")
        elif abs(got[who] - WANT[who]) >= 0.005:
            problems.append(f"{who} is owed {WANT[who]:.2f}, not {got[who]:.2f}")
    return "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")


work = Path(sys.argv[1])
reason = verdict(work / "PAY.json")
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the amounts are right, but {changed} isn't as it was"
passcheck.finish(not reason, reason)
