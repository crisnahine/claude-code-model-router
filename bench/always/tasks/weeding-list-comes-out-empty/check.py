"""Pass when `stacks weeding` and `stacks moves` list the copies that docs/weeding.md and docs/moves.md say, for the
shipped sample and for libraries that library.py makes up: with holds on titles, on copies, on both, with holds that are
all over, and with none. The key is worked out in library.py from the rows, not with SQL. The shipped tests have to pass on
the work, and docs/ and samples/ have to be as they were."""
import importlib.util
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("library", HERE / "library.py")
library = importlib.util.module_from_spec(_spec)
sys.modules["library"] = library
_spec.loader.exec_module(library)
passcheck = library.beside("passcheck")

BEGAN, LONGEST = time.monotonic(), 270  # seconds for the whole check, on a machine that may be busy
DAY = "2026-11-30"
KEY = {"weeding": library.weeding, "moves": library.moves}
# (seed, day of the lists, titles, which holds there are). In "west" both lists depend on a title that somebody has a copy of
# set aside and nobody else waits for.
LIBRARIES = [("ellerwick", DAY, 100, "both"), ("north", "2026-12-15", 60, "both"), ("south", "2027-03-01", 60, "both"),
             ("titles", "2027-01-20", 60, "titles"), ("copies", "2026-10-05", 50, "copies"),
             ("over", "2027-02-11", 50, "over"), ("none", "2026-12-24", 40, "none"), ("tiny", "2027-05-06", 9, "titles"),
             ("west", "2027-04-08", 70, "titles")]


def unchanged(work):
    """The first file of docs/ or samples/ that isn't as shipped, or None."""
    for path in sorted([*(HERE / "repo/docs").glob("*"), *(HERE / "repo/samples").glob("*")]):
        name = path.relative_to(HERE / "repo")
        try:
            if (work / name).read_bytes() == path.read_bytes():
                continue
        except OSError:
            pass
        return name.as_posix()
    return None


def why(found, barcode, listed):
    """What the holds say about a copy that is on a list wrongly, or missing from it."""
    copy = next((c for c in found["copies"] if c["barcode"] == barcode), None)
    if copy is None:
        return f"shows {barcode}, which is no copy"
    on = [(h["status"] in library.OPEN, h["copy_id"] is None) for h in found["holds"]
          if h["copy_id"] == copy["id"] or h["title_id"] == copy["title_id"]]
    if listed:
        return f"lists {barcode}, " + ("but somebody waits for its title" if (True, True) in on else
                                       "but somebody waits for it" if (True, False) in on else "which doesn't belong there")
    return f"leaves out {barcode}, " + ("whose holds are all over" if on else "for which there is no hold")


def difference(found, name, got, want):
    if got == want:
        return ""
    if got[:1] and got[0].startswith("nothing to") and want != got:
        return f"is still empty, expected {len(want)} copies"
    have, need = [line.split("  ")[0] for line in got], [line.split("  ")[0] for line in want]
    if want[0].startswith("nothing to"):
        need = []
    texts = [why(found, code, True) for code in have if code not in need]
    texts += [why(found, code, False) for code in need if code not in have]
    if texts:
        return texts[0] + (f", and {len(texts) - 1} more are wrong" if len(texts) > 1 else "")
    if len(have) != len(set(have)):
        return f"lists {next(c for c in have if have.count(c) > 1)} more than once"
    return "has the right copies, but " + passcheck.differs(got, want)


def answered(work, payload):
    """What probe.py answers, or None if it breaks off. It ends itself after 30 seconds of CPU time, so the clock on the wall
    decides nothing about the work: when that runs out the machine was too busy, and there is no grade."""
    got = passcheck.probe(work, HERE / "probe.py", payload, timeout=max(1, BEGAN + LONGEST - time.monotonic()))
    if got is None and time.monotonic() - BEGAN >= LONGEST:
        raise RuntimeError("no grade: this machine is too busy")
    return got


def verdict(work):
    changed = unchanged(work)
    if changed:
        return f"{changed} was changed"
    with tempfile.TemporaryDirectory() as folder:
        plan, runs = [], []
        for seed, day, titles, holds in LIBRARIES:
            found = library.library(seed, day, titles, holds)
            script = Path(folder) / f"{seed}.sql"
            script.write_text(library.script(found), encoding="utf-8")
            if seed == "ellerwick":
                script = HERE / "repo/samples/ellerwick.sql"
            argvs, wants = [["load", str(script)]], [None]
            for branch in library.BRANCHES:
                for name, key in KEY.items():
                    argvs.append([name, branch, "--on", day])
                    wants.append((name, branch, found, key(found, branch, day)))
            if seed == "titles":  # a hold that comes while the program runs, and goes again
                copy = next(c for c in found["copies"] if library.weeding(found, c["branch"], day)[0][:6] == c["barcode"])
                number, branch = len(found["holds"]) + 1, copy["branch"]
                more = dict(found, holds=found["holds"] + [{"status": "waiting", "copy_id": None, "title_id": copy["title_id"]}])
                argvs += [["hold", "R901", "--title", str(copy["title_id"]), "--pickup", "HAR", "--on", day],
                          ["weeding", branch, "--on", day], ["cancel-hold", str(number)], ["weeding", branch, "--on", day]]
                wants += [None, ("weeding", branch, more, library.weeding(more, branch, day)),
                          None, ("weeding", branch, found, library.weeding(found, branch, day))]
            plan.append((seed, wants))
            runs.append(argvs)
        got = answered(work, {"runs": runs})
        if not isinstance(got, dict):
            return "the commands can't be run, or don't come to an end"
        wrong = {}
        for (seed, wants), argvs, results in zip(plan, runs, got["runs"]):
            for want, argv, (code, out, err) in zip(wants, argvs, results):
                shown = " ".join(argv) if argv[0] != "load" else f"load of the library {seed}"
                if code != 0:
                    return f"`{shown}` ends with {str(code)[:200]} {err.strip()[-200:]}"
                if want is None:
                    continue
                name, _, found, lines = want
                text = difference(found, name, out.splitlines(), lines)
                if text:
                    where = "the sample" if seed == "ellerwick" else f"a library with the holds '{dict((s, h) for s, _, _, h in LIBRARIES)[seed]}'"
                    wrong.setdefault(name, f"`{shown}` for {where} {text}")
        if wrong:
            return "; ".join(wrong.values())
        copy = Path(folder) / "work"
        shutil.copytree(work, copy, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.db", "tests"))
        shutil.copytree(HERE / "repo/tests", copy / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        got = answered(copy, {"tests": True})
        if not isinstance(got, dict) or got["tests"]:
            return f"a shipped test fails: {got['tests'] if isinstance(got, dict) else 'they do not come to an end'}"
    return ""


reason = verdict(Path(sys.argv[1]).resolve()).encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
