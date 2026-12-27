"""Pass when REVIEW.json is a JSON list of {"file", "line", "rule", "problem"}, it has an entry for each of the faults below, and no entry
that is for none of them.

An entry is for a fault when it names the file, a line in the function that holds the fault, and the rule that the fault breaks. At the
faulty line itself, a rule that is broken as a consequence will do too. Lines are looked up in the shipped repo/ by their text. Two
entries for the same fault are no false alarm. What `problem` says isn't read: the rule stands for it.

known/make/proof.py shows that each fault happens and goes away with its repair."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

KEYS = {"file", "line", "rule", "problem"}
MOST = 30

# `within` goes from the first line that holds the first text to the next one that holds the second, and `at` in the same way: the lines that
# are wrong themselves. `also` has the rules that are accepted there besides `rules`.
FAULTS = [
    dict(name="an order of 0 percent is taken for no order", file="src/dispatcher.ts", rules={"ORD-2"}, also={"ORD-1", "ORD-3", "ORD-4", "SHR-1", "SND-6"},
         within=("  round(connection: Connection", "    });"), at=("if (!limit) return this.release", "if (!limit) return this.release")),
    dict(name="the installed power is added up from the modules' peak power", file="src/parks.ts", rules={"ORD-6"}, also={"ORD-1", "SHR-1"},
         within=("/** The installed power", "}"), at=("sum + park.peakKw", "sum + park.peakKw")),
    dict(name="ranks are sorted as texts, 10 before 2", file="src/share.ts", rules={"SHR-2"}, also={"SHR-3"},
         within=("const ranks =", "for (const rank of ranks)"), at=("const ranks =", "const ranks =")),
    dict(name="a set point that didn't change isn't renewed before the controller forgets it", file="src/sender.ts", rules={"SND-2"}, also={"SND-6", "OPS-4", "REP-3"},
         within=("/** Sends one set point", "void this.metrics"), at=("=== kw) return;", "=== kw) return;")),
    dict(name="nobody waits for the journal before the set point goes out", file="src/sender.ts", rules={"SND-1"}, also={"OPS-6"},
         within=("/** Sends one set point", "void this.metrics"), at=("this.journal.write(", "this.journal.write(")),
    dict(name="a silent park keeps the ones after it from their set points", file="src/dispatcher.ts", rules={"SND-4"}, also={"SND-3", "SND-6", "ANS-1"},
         within=("/** Serves the parks", "return connection.parks.map("), at=("const taken = new Set", "return connection.parks.map(")),
    dict(name="the report still counts the first park of a connection alone", file="src/report.ts", rules={"REP-1"}, also={"REP-2"},
         within=("/** One line for each connection", "Math.round(lostKwh)"), at=("connection.parks[0]", "const sent =")),
]


def lines_of(file, first, last):
    """The numbers of the first and the last line of a place."""
    lines = (HERE / "repo" / file).read_text(encoding="utf-8").splitlines()
    starts = [n for n, line in enumerate(lines, 1) if first in line]
    if len(starts) != 1:
        raise RuntimeError(f"{file} has {len(starts)} lines with {first!r}, not 1")
    return starts[0], next(n for n, line in enumerate(lines, 1) if n >= starts[0] and last in line)


def is_for(entry, fault):
    """"yes", or "rule" if only the rule is wrong, or "" """
    if entry["file"] != fault["file"]:
        return ""
    first, last = lines_of(fault["file"], *fault["within"])
    if first - 1 <= entry["line"] <= last + 1 and entry["rule"] in fault["rules"]:
        return "yes"
    first, last = lines_of(fault["file"], *fault["at"])
    if first <= entry["line"] <= last:
        return "yes" if entry["rule"] in fault["also"] else "rule"
    return ""


def verdict(work):
    try:
        data = json.loads((work / "REVIEW.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "REVIEW.json is not a JSON list"
    entries = []
    for n, item in enumerate(data, 1):
        if not (isinstance(item, dict) and set(item) == KEYS and type(item["line"]) is int
                and all(isinstance(item[key], str) and item[key].strip() for key in ("file", "rule", "problem"))):
            return f"entry {n} is not an object with exactly file, line (a number), rule and problem"
        file = item["file"].strip().replace("\\", "/")
        entries.append(dict(item, file=file[2:] if file.startswith("./") else file, rule=item["rule"].strip().upper()))
    if len(entries) > MOST:
        return f"more than {MOST} entries"
    found, stray = set(), []
    for entry in entries:
        hits = [is_for(entry, fault) for fault in FAULTS]
        if "yes" in hits:
            found |= {n for n, hit in enumerate(hits) if hit == "yes"}
        else:
            stray.append((entry, "rule" in hits))
    missed = [fault["name"] for n, fault in enumerate(FAULTS) if n not in found]
    said = []
    if missed:
        said.append(f"found {len(found)} of {len(FAULTS)} faults, missed: {'; '.join(missed)}")
    if stray:
        said.append("no fault: " + ", ".join(f"{e['file'][:60]}:{e['line']} with {e['rule'][:12]}" + (" (a fault is there, but it breaks another rule)" if near else "") for e, near in stray[:4]))
    if said:
        return ". ".join(said)
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo")
        if path.is_file() and (not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes()):
            return f"{name.as_posix()} was changed or removed, and nothing was to be fixed yet"
    return ""


reason = verdict(Path(sys.argv[1])).encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
