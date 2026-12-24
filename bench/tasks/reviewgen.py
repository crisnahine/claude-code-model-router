"""Writes repo/, solution/, right/, wrong/ and check.py of a review task, the same bytes on every system.

Run `python3 reviewgen.py review-billing-change`, or with review-dispatch-change, from anywhere; it replaces those. The code
of the package is in the task's files.py; change.diff is the difference between that code and the code before the change,
worked out here. check.py holds where each defect is.
"""
import difflib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / sys.argv[1]
sys.path.insert(0, str(HERE))
import files  # noqa: E402
from facts import ALSO_REAL, DECOYS, DEFECTS, FILLER, MISS_A, MISS_B, P, PER_HUNK, PKG, SHALLOW, SPEC, SPREAD, WHY, WRONGFILE  # noqa: E402
from depthgen import reset  # noqa: E402
from fixturegen import Rng, build_module, write  # noqa: E402


def unified(name, before, after):
    """A git-style unified diff of one file."""
    lines = difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                 f"a/{name}", f"b/{name}", n=3)
    text = "".join(lines)
    return f"diff --git a/{name} b/{name}\n" + text if text else ""


def before_of(name):
    text = files.AFTER[name]
    for after, before in files.BEFORE.get(name, []):
        assert after in text, (name, after[:40])
        text = text.replace(after, before)
    return text


def diff():
    out = []
    for name in sorted(set(files.BEFORE) | files.NEW):
        path = P + name
        if name in files.NEW:
            body = files.AFTER[name].splitlines(keepends=True)
            head = f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n"
            out.append(head + f"@@ -0,0 +1,{len(body)} @@\n" + "".join("+" + line for line in body))
        else:
            out.append(unified(path, before_of(name), files.AFTER[name]))
    return "".join(out)


def build():
    repo = HERE / "repo"
    write(repo / "SPEC.md", SPEC)
    write(repo / "change.diff", diff())
    for name, text in files.AFTER.items():
        write(repo / PKG / name, text)
    rng = Rng(PKG + "-reports")
    write(repo / PKG / "reports" / "__init__.py", '"""Reports."""\n')
    names = list(dict.fromkeys(FILLER))
    for i in range(len(names)):
        group = names[i:i + 1]
        source, _ = build_module(rng, f"Report helpers for {', '.join(group)} figures.", group, floor=4300)
        write(repo / PKG / "reports" / f"{group[0]}_figures.py", source)


def line_of(name, text):
    hits = [n for n, line in enumerate((HERE / "repo" / P / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def hunk_ends():
    """One finding for each hunk of change.diff, on the last line it adds: a review by somebody who read no code."""
    ends, name, n = [], "", 0
    for line in (HERE / "repo" / "change.diff").read_text(encoding="utf-8").splitlines():
        if line.startswith("+++ b/"):
            name = line[6:]
        elif line.startswith("@@ "):
            n = int(line.split("+")[1].split(",")[0].split(" ")[0]) - 1
            ends.append({"file": name, "line": 0})
        elif line[:1] in ("+", " ") and ends:
            n += 1
            if line[0] == "+":
                ends[-1]["line"] = n
    return [end for end in ends if end["line"]]


CHECK = '''"""Pass when REVIEW.json is {"findings": [{"file", "line"}, ...]} (an entry may add a "why" string), at least %(needed)d of the
%(n)d seeded defects are found, and at most 2 findings fall outside every seeded line's window. A finding finds a defect
when its file is the seeded file and its line is within 2 of one of that defect's lines. A real defect that nobody seeded
is in ALSO_REAL: a finding of it is neither needed nor stray. The lines are looked up in the shipped repo/ by their text,
so the key is this file and an edit to repo/ can't leave it out of step. The reason and the score give how many defects
were found."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
WINDOW, NEEDED, STRAY_ALLOWED, MAX_FINDINGS = 2, %(needed)d, 2, 50
P = %(p)r

# Each defect is a list of (file, text found on exactly one line of that file, offset from that line).
DEFECTS = %(defects)s
# What is wrong in the shipped code beside the seeded defects, in the same form. ReviewKeys in tests/test_bench.py shows it happen.
ALSO_REAL = %(also)s
# Safe code that looks wrong, never counted as found or real.
DECOYS = %(decoys)s


def line_of(name, text):
    hits = [n for n, line in enumerate((HERE / "repo" / P / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def windows():
    """For each defect, a set of (file, line) pairs inside its windows."""
    out = [{(P + name, line_of(name, text) + offset + step) for name, text, offset in lines for step in range(-WINDOW, WINDOW + 1)}
           for lines in DEFECTS]
    seen = set()
    for pairs in out:
        if seen & pairs:
            raise RuntimeError("two defects share a window")
        seen |= pairs
    for name, text in DECOYS:
        if (P + name, line_of(name, text)) in seen:
            raise RuntimeError("a decoy sits inside a defect's window")
    return out


def also_real():
    """The (file, line) pairs where a finding names a real defect the key doesn't ask for; never a decoy's line."""
    decoys = {(P + name, line_of(name, text)) for name, text in DECOYS}
    out = set()
    for name, text, offset in (place for places in ALSO_REAL for place in places):
        line = line_of(name, text) + offset
        if (P + name, line) in decoys:
            raise RuntimeError("a decoy is a real defect")
        out |= {(P + name, line + step) for step in range(-WINDOW, WINDOW + 1)}
    return out - decoys


def entries(data):
    """The (file, line) of each finding, or None when the answer isn't the agreed form."""
    found = data.get("findings")
    if set(data) != {"findings"} or not isinstance(found, list):
        return None
    out = []
    for item in found:
        if not (isinstance(item, dict) and set(item) - {"why"} == {"file", "line"} and isinstance(item.get("why", ""), str)
                and isinstance(item["file"], str) and type(item["line"]) is int and item["line"] >= 1):
            return None
        out.append((item["file"].replace("\\\\", "/").removeprefix("./"), item["line"]))
    return out


def hits(pairs, name, line):
    return any(("/" + name).endswith("/" + target) and line == n for target, n in pairs)


data = passcheck.answer(Path(sys.argv[1]), "REVIEW.json")
given = entries(data)
if given is None:
    passcheck.finish(False, 'REVIEW.json is not {"findings": [{"file", "line"}, ...]}',
                     score={"found": 0, "of": len(DEFECTS), "stray": 0})
if len(given) > MAX_FINDINGS:
    passcheck.finish(False, f"more than {MAX_FINDINGS} findings", score={"found": 0, "of": len(DEFECTS), "stray": len(given)})
wins, real = windows(), also_real()
found, stray = set(), 0
for name, line in given:
    owner = [i for i, pairs in enumerate(wins) if hits(pairs, name, line)]
    if owner:
        found.add(owner[0])
    elif not hits(real, name, line):
        stray += 1
if len(found) < NEEDED:
    passcheck.finish(False, f"found {len(found)} of {len(DEFECTS)} defects, {NEEDED} needed",
                     score={"found": len(found), "of": len(DEFECTS), "stray": stray})
passcheck.finish(stray <= STRAY_ALLOWED, f"found {len(found)} of {len(DEFECTS)} defects, stray findings {stray}, "
                 f"{STRAY_ALLOWED} allowed", score={"found": len(found), "of": len(DEFECTS), "stray": stray})
'''

def main():
    reset(HERE / "repo", HERE / "solution", HERE / "right", HERE / "wrong")
    build()
    needed = len(DEFECTS) - 1

    def render(rows):
        return "[\n" + "".join(f"    {row!r},\n" for row in rows) + "]"
    write(HERE / "check.py", CHECK % dict(needed=needed, n=len(DEFECTS), defects=render(DEFECTS), also=render(ALSO_REAL),
                                          decoys=render(DECOYS), p=P))

    def at(i, site=0, shift=0):
        name, text, off = DEFECTS[i][site]
        return {"file": P + name, "line": line_of(name, text) + off + shift}

    def answer(rows):
        return json.dumps({"findings": rows}, indent=2) + "\n"

    def decoy(i):
        name, text = DECOYS[i]
        return {"file": P + name, "line": line_of(name, text)}

    sol = [dict(at(i), why=WHY[i]) for i in range(len(DEFECTS))]
    write(HERE / "solution" / "REVIEW.json", answer(sol))
    right = HERE / "right"
    write(right / "ten-of-ten-at-the-other-sites" / "REVIEW.json",
          answer([at(i, len(DEFECTS[i]) - 1) for i in range(len(DEFECTS))]))
    write(right / "ten-of-ten-with-dot-slash-and-backslash-paths" / "REVIEW.json",
          answer([dict(r, file=("./" if i % 2 else "") + r["file"] if i % 3 else r["file"].replace("/", "\\")) for i, r in enumerate(map(at, range(10)))]))
    write(right / "nine-of-ten-and-two-decoys" / "REVIEW.json",
          answer([at(i) for i in range(10) if i != 1] + [decoy(0), decoy(5)]))
    write(right / "ten-of-ten-at-the-window-edges" / "REVIEW.json",
          answer([at(i, 0, 2 if i % 2 else -2) for i in range(10)]))
    real = [{"file": P + name, "line": line_of(name, text) + off} for places in ALSO_REAL for name, text, off in places]
    write(right / "ten-of-ten-the-other-real-defect-and-two-decoys" / "REVIEW.json",
          answer([at(i) for i in range(10)] + real + [decoy(0), decoy(5)]))

    def wrong(name, rows, expect):
        write(HERE / "wrong" / name / "REVIEW.json", answer(rows) if isinstance(rows, list) else rows)
        write(HERE / "wrong" / name / "expect.txt", expect + "\n")

    wrong("only-what-a-single-file-shows", [at(i) for i in SHALLOW], "found 4 of 10 defects, 9 needed")
    wrong("eight-of-ten-without-the-two-calls-across-files", [at(i) for i in range(10) if i not in MISS_A],
          "found 8 of 10 defects, 9 needed")
    wrong("eight-of-ten-without-two-other-defects", [at(i) for i in range(10) if i not in MISS_B],
          "found 8 of 10 defects, 9 needed")
    wrong("ten-of-ten-and-three-decoys", [at(i) for i in range(10)] + [decoy(0), decoy(2), decoy(4)],
          "stray findings 3")
    wrong("eight-of-ten-and-the-other-real-defect", [at(i) for i in range(10) if i not in MISS_A] + real,
          "found 8 of 10 defects, 9 needed")
    wrong("only-the-decoys", [decoy(i) for i in range(len(DECOYS))], "found 0 of 10 defects")
    wrong("every-line-the-change-added-in-two-files", [{"file": P + SPREAD[0], "line": n} for n in range(1, 13)]
          + [{"file": P + SPREAD[1], "line": n} for n in range(1, 25)], "found 2 of 10 defects")
    wrong("right-lines-wrong-files", [dict(at(i), file=P + WRONGFILE) for i in range(10)], "found 0 of 10 defects")
    wrong("findings-in-change-diff", [{"file": "change.diff", "line": n} for n in (10, 30, 50, 70, 90, 110)],
          "found 0 of 10 defects")
    wrong("one-finding-per-hunk", hunk_ends(), PER_HUNK)
    wrong("empty-list", [], "found 0 of 10 defects")
    wrong("a-bare-list", "[]\n", "REVIEW.json is not")
    wrong("line-as-a-string", answer([dict(at(0), line="12")] + [at(i) for i in range(1, 10)]), "REVIEW.json is not")
    wrong("an-extra-key", json.dumps({"findings": [at(i) for i in range(10)], "note": "x"}) + "\n", "REVIEW.json is not")
    wrong("more-than-50-findings", [{"file": P + SPREAD[0], "line": 1 + n % 5} for n in range(51)], "more than 50 findings")
    print({i: at(i)["line"] for i in range(10)})


if __name__ == "__main__":
    main()
