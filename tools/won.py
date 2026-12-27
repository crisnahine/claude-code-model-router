"""Keeps bench/won.json, the record of what won the benchmark: a fingerprint of each protected part of the design, and the round that won with it.
docs/STRATEGY.md says which parts those are and why. tests/mod/won.ts takes the fingerprints, which needs Node.js 22.15 or later. Run from the repository root:
python3 tools/won.py                                   says how each part stands
python3 tools/won.py --renew docs/BENCHMARK_0.3.2.md   puts the parts on record as what that round won with
python3 tools/won.py --pending "what is tried"         puts the parts that changed on record as waiting for a round, which holds up a release
python3 tools/won.py --release origin/main             fails where a release has such a part, or a page with a place left to fill
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from plugin_version import MANIFEST, PLUGIN

ROOT = Path(__file__).resolve().parent.parent
RECORD = "bench/won.json"
PENDING = "pending"
# The two sentences for the verdict in bench/everyday/RULES.md, where they were fixed before the first paid run.
WON, LOST = "Model Router won this benchmark", "Model Router didn't win this benchmark"
PLACE = re.compile(r"<!--\s*to fill\b:?\s*(.*?)\s*-->", re.S | re.I)


def fingerprints(root: Path = ROOT) -> dict[str, str]:
    """Each protected part of the plugin under `root`, as it behaves in the sessions that tests/mod/won.ts plays."""
    done = subprocess.run([shutil.which("node") or "node", "--no-warnings", "--experimental-strip-types", str(root / "tests/mod/won.ts")],
                          capture_output=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"tests/mod/won.ts failed. It needs Node.js 22.15 or later.\n{done.stderr}")
    return json.loads(done.stdout)


def measured(build: str, root: Path = ROOT) -> dict[str, str]:
    """The same of the plugin at the commit `build`, in the sessions that the tests play now."""
    packed = subprocess.run(["git", "archive", build, PLUGIN], cwd=root, capture_output=True)
    if packed.returncode:
        raise SystemExit(f"{build}, the build that was measured, isn't in this repository. Fetch it, then run this again.")
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["tar", "-x", "-C", folder], input=packed.stdout, check=True)
        shutil.copytree(root / "tests/mod", Path(folder) / "tests/mod")
        return fingerprints(Path(folder))


def read(root: Path = ROOT) -> dict:
    return json.loads((root / RECORD).read_text(encoding="utf-8"))


def write(record: dict, root: Path = ROOT) -> None:
    (root / RECORD).write_bytes((json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode())


def build_of(page: str, root: Path = ROOT) -> str:
    """The commit that a result page says was measured. Stops at a page that isn't there, or that names no won round."""
    if not re.fullmatch(r"docs/BENCHMARK_[\w.]+\.md", page) or not (root / page).is_file():
        raise SystemExit(f"{page} is no result page. Name one that exists, as docs/BENCHMARK_<version>.md.")
    text = " ".join((root / page).read_text(encoding="utf-8").split())
    if LOST in text:
        raise SystemExit(f"{page} says that the round wasn't won, so its build is no design to keep to.")
    if WON not in text:
        raise SystemExit(f'{page} names no verdict. The page of a won round has the sentence of the rule: "{WON}".')
    found = re.search(r"\*\*What was measured:\*\*.{0,300}?`([0-9a-f]{7,40})`", text)
    if not found:
        raise SystemExit(f'{page} doesn\'t say which build ran. Name its commit in the line "**What was measured:**".')
    return found[1]


def renew(page: str, root: Path = ROOT) -> str:
    """Puts every part on record as what the round of `page` won with, where the build that ran has each part as it is now."""
    build = build_of(page, root)
    now, then = fingerprints(root), measured(build, root)
    other = [name for name in now if now[name] != then.get(name)]
    if other:
        raise SystemExit(f"{page} measured {build}, which differs from this build in: {', '.join(other)}. So that round says nothing about these. They need one of their own.")
    write({**read(root), "parts": {name: {"fingerprint": print_, "round": page, "build": build} for name, print_ in now.items()}}, root)
    return f"{RECORD}: every part is on record as what won in {page}."


def pend(why: str, root: Path = ROOT) -> str:
    """Puts the parts that changed on record as waiting for a round. The others keep the one they won."""
    if not why.strip():
        raise SystemExit('Say what is tried, as in --pending "a new line for large builds".')
    record, now = read(root), fingerprints(root)
    other = [name for name in now if now[name] != record["parts"].get(name, {}).get("fingerprint")]
    write({**record, "parts": {name: {"fingerprint": now[name], "round": PENDING, "why": why.strip()} if name in other else record["parts"][name] for name in now}}, root)
    return f"{RECORD}: waiting for a round: {', '.join(other)}. No release goes out with that." if other else "No part changed, so the record stays as it is."


def places(root: Path = ROOT) -> list[tuple[str, int, str]]:
    """Each place in a page that is marked as still to fill: the page, the line and what goes there. A mark in backticks only speaks of one."""
    out = []
    for path in sorted({*root.glob("*.md"), *(root / "docs").glob("*.md"), *(root / "bench").glob("*.md"), *(root / PLUGIN).rglob("*.md"),
                        *(root / ".claude/skills").rglob("*.md"), *(root / "site").glob("*.html"), *(root / "site").glob("*.txt")}):
        text = re.sub(r"`[^`\n]*`", lambda code: " " * len(code[0]), path.read_text(encoding="utf-8"))
        out += [(path.relative_to(root).as_posix(), text.count("\n", 0, one.start()) + 1, " ".join(one[1].split())) for one in PLACE.finditer(text)]
    return out


def waiting(root: Path = ROOT) -> list[str]:
    """All that no release goes out with, one line each, as GitHub shows it beside the file."""
    parts = [f'::error file={RECORD}::"{name}" waits for a won round: {part.get("why", "")}' for name, part in read(root)["parts"].items() if part["round"] == PENDING]
    return parts + [f"::error file={page},line={line}::a place is left to fill: {what}" for page, line, what in places(root)]


def version(ref: str, root: Path = ROOT) -> str:
    done = subprocess.run(["git", "show", f"{ref}:{MANIFEST}"], cwd=root, capture_output=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"{ref} has no {MANIFEST} in this repository")
    return json.loads(done.stdout)["version"]


def release(base: str, root: Path = ROOT) -> str:
    """Stops a release that has something waiting. The merge of a new version into `main` is the release (docs/RELEASING.md)."""
    old, new = version(base, root), version("HEAD", root)
    if old == new:
        return f"No release: the version is still {new}."
    found = waiting(root)
    if found:
        raise SystemExit("\n".join([*found, f"Version {new} can't go out like this. docs/STRATEGY.md says what a protected part needs."]))
    return f"Version {new} can go out: each protected part has its won round, and no page has a place left to fill."


def state(root: Path = ROOT) -> str:
    parts, now = read(root)["parts"], fingerprints(root)
    rows = [(name, "as on record" if now.get(name) == part["fingerprint"] else "CHANGED", f"{PENDING}: {part.get('why', '')}" if part["round"] == PENDING else part["round"])
            for name, part in parts.items()]
    return "\n".join(f"{name:<22}{stands:<14}{round_}" for name, stands, round_ in rows)


def main(args: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="won", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    one = parser.add_mutually_exclusive_group()
    one.add_argument("--renew", metavar="PAGE", help="the result page of the round that won")
    one.add_argument("--pending", metavar="WHY", help="what is tried, in a few words")
    one.add_argument("--release", metavar="BASE", help="the branch the release merges into, such as origin/main")
    asked = parser.parse_args(args)
    if asked.renew is not None:
        print(renew(asked.renew))
    elif asked.pending is not None:
        print(pend(asked.pending))
    elif asked.release is not None:
        print(release(asked.release))
    else:
        print(state())


if __name__ == "__main__":
    main()
