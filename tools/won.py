"""Keeps bench/won.json, the record of what won the benchmark: a fingerprint of each protected part of the design, and the round that won with it.
docs/STRATEGY.md says which parts those are and why. tests/mod/won.ts takes the fingerprints, which needs Node.js 22.15 or later. Run from the repository root:
python3 tools/won.py                                   says how each part stands
python3 tools/won.py --renew docs/BENCHMARK_<model>.md   puts the parts that the build of that round had on record as what it won with
python3 tools/won.py --pending "what is tried"         puts the parts that changed on record as waiting for a round, which holds up a release
python3 tools/won.py --decided "why"                   puts changed option defaults on record as the maintainer's decision, which no round judged
python3 tools/won.py --release origin/main             fails where a release has such a part or a record that isn't true, or where a page isn't ready for it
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
# The maintainer may ship other defaults without a round. The record, the release and the pages then say so. No other part can go out like that.
DECIDED, DEFAULTS = "decided", "option defaults"
# The two sentences for the verdict in bench/everyday/RULES.md, where they were fixed before the first paid run.
WON, LOST = "Model Router won this benchmark", "Model Router didn't win this benchmark"
# The line on a round's page that says for which of the parts it counts.
JUDGED = re.compile(r"\*\*What this round judged:\*\* (session routing|the guide for agents)\.")
PLACE = re.compile(r"<!--\s*to fill\b:?\s*(.*?)\s*-->", re.S | re.I)
TESTING = "docs/TESTING.md"
RAN_AT = re.compile(r"\bCI ran at `([0-9a-f]{7,40})`")
PAGES = ("*.md", "docs/**/*.md", "bench/*.md", "bench/*/*.md", f"{PLUGIN}/**/*.md", ".claude/skills/**/*.md", ".github/**/*.md", "site/**/*.html", "site/**/*.txt")


def fingerprints(root: Path = ROOT) -> dict[str, str]:
    """Each protected part of the plugin under `root`, as it behaves in the sessions that tests/mod/won.ts plays."""
    node = shutil.which("node")
    if not node:
        raise SystemExit("no node on PATH: tools/won.py needs Node.js 22.15 or later")
    done = subprocess.run([node, "--no-warnings", "--experimental-strip-types", str(root / "tests/mod/won.ts")],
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
        subprocess.run(["tar", "-xf", "-", "-C", folder], input=packed.stdout, check=True)
        shutil.copytree(root / "tests/mod", Path(folder) / "tests/mod")
        return fingerprints(Path(folder))


def read(root: Path = ROOT) -> dict:
    try:
        record = json.loads((root / RECORD).read_text(encoding="utf-8"))
        record["parts"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"{RECORD} can't be read: {exc!r}") from None
    return record


def write(record: dict, root: Path = ROOT) -> None:
    (root / RECORD).write_bytes((json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode())


def build_of(page: str, root: Path = ROOT) -> str:
    """The commit that a result page says was measured. Stops at a page that isn't there, or that names no won round or a build that no round froze."""
    if not re.fullmatch(r"docs/BENCHMARK_[\w.-]+\.md", page) or not (root / page).is_file():
        raise SystemExit(f"{page} is no result page. Name one that exists, as docs/BENCHMARK_<model>.md.")
    text = " ".join((root / page).read_text(encoding="utf-8").split())
    if LOST in text:
        raise SystemExit(f"{page} says that the round wasn't won, so its build is no design to keep to.")
    if WON not in text:
        raise SystemExit(f'{page} names no verdict. The page of a won round has the sentence of the rule: "{WON}".')
    found = re.search(r"\*\*What was measured:\*\*.{0,300}?`([0-9a-f]{7,40})`", text)
    if not found:
        raise SystemExit(f'{page} doesn\'t say which build ran. Name its commit in the line "**What was measured:**".')
    build = found[1]
    frozen = [json.loads(path.read_text(encoding="utf-8"))["commit"] for path in sorted(root.glob("bench/*/FROZEN.json")) if f"bench/{path.parent.name}/" in text]
    if not any(build.startswith(commit) or commit.startswith(build) for commit in frozen):
        raise SystemExit(f"{page} names {build}, and no round froze that build. The page has to link its round's folder in bench/, whose FROZEN.json has the commit that ran.")
    return build


def judged(page: str, name: str, root: Path = ROOT) -> bool:
    """Whether the round of `page` says anything about the part `name`. A round of single requests starts no agent, and one of work with agents isn't about the sorting."""
    found = JUDGED.findall(" ".join((root / page).read_text(encoding="utf-8").split()))
    if len(found) != 1:
        raise SystemExit(f'{page} doesn\'t say what the round judged. Give it one line, "**What this round judged:** session routing." or "**What this round judged:** the guide for agents."')
    return name.startswith("guide ") == (found[0] == "the guide for agents")


def renew(page: str, root: Path = ROOT) -> str:
    """Puts each part that the round of `page` judged, and that its build had as it is now, on record as what that round won with. The others stay as they stand."""
    build, record = build_of(page, root), read(root)
    now, then = fingerprints(root), measured(build, root)
    left = [name for name in now if not judged(page, name, root)]
    other = [name for name in now if name not in left and now[name] != then.get(name)]
    said = f"{page} measured {build}, which differs from this build in: {', '.join(other)}. So that round says nothing about these. They need one of their own."
    same = {name: {"fingerprint": print_, "round": page, "build": build} for name, print_ in now.items() if name not in other + left}
    if not same:
        raise SystemExit(said)
    record["parts"].update(same)
    write(record, root)
    return "\n".join([f"{RECORD}: on record as what won in {page}: {', '.join(same)}.", *([said] if other else []), *([f"That round judged nothing else, so these stay as they stand: {', '.join(left)}."] if left else [])])


def pend(why: str, root: Path = ROOT) -> str:
    """Puts the parts that changed on record as waiting for a round. The others keep the one they won. One that waits already goes on waiting for what changed before, too."""
    why = why.strip()
    if not why:
        raise SystemExit('Say what is tried, as in --pending "a new line for large builds".')
    record, now = read(root), fingerprints(root)
    parts, other = record["parts"], []
    for name, print_ in now.items():
        was = parts.get(name, {})
        if was.get("fingerprint") != print_:
            before = [one for one in was.get("why", "").split("; ") if one not in ("", why)]
            parts[name] = {"fingerprint": print_, "round": PENDING, "why": "; ".join([*before, why])}
            other.append(name)
    write(record, root)
    return f"{RECORD}: waiting for a round: {', '.join(other)}. No release goes out with that." if other else "No part changed, so the record stays as it is."


def decide(why: str, root: Path = ROOT) -> str:
    """Puts the option defaults on record as what the maintainer decided. Only on their word: no round has judged them."""
    why, record, now = why.strip(), read(root), fingerprints(root)
    if not why:
        raise SystemExit('Say who decided and why, as in --decided "by the maintainer on 2026-12-28: ...".')
    if record["parts"].get(DEFAULTS, {}).get("fingerprint") == now[DEFAULTS]:
        return f"The {DEFAULTS} are as on record, so the record stays as it is."
    record["parts"][DEFAULTS] = {"fingerprint": now[DEFAULTS], "round": DECIDED, "why": why}
    write(record, root)
    return f"{RECORD}: the {DEFAULTS} are on record as decided, and not as won: {why}"


def places(root: Path = ROOT) -> list[tuple[str, int, str]]:
    """Each place in a page that is marked as still to fill: the page, the line and what goes there. A mark in backticks only speaks of one."""
    out = []
    for path in sorted({path for pattern in PAGES for path in root.glob(pattern)}, key=Path.as_posix):  # Windows sorts paths without their case
        text = re.sub(r"`[^`\n]*`", lambda code: " " * len(code[0]) if "<!--" in code[0] else code[0], path.read_text(encoding="utf-8"))
        out += [(path.relative_to(root).as_posix(), text.count("\n", 0, one.start()) + 1, " ".join(one[1].split())) for one in PLACE.finditer(text)]
    return out


def waiting(root: Path = ROOT) -> list[str]:
    """All that no release goes out with, one line each, as GitHub shows it beside the file."""
    parts = [f'::error file={RECORD}::"{name}" waits for a won round: {part.get("why", "")}' for name, part in read(root)["parts"].items() if part["round"] == PENDING]
    return parts + [f"::error file={page},line={line}::a place is left to fill: {what}" for page, line, what in places(root)]


def at(ref: str, path: str, root: Path = ROOT) -> str | None:
    """The file `path` as the commit `ref` has it, None where it has none."""
    done = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True, encoding="utf-8")
    return None if done.returncode else done.stdout


def untrue(base: str, root: Path = ROOT) -> list[str]:
    """Each part that does something else than the record says, or than the build of the round it names. So no edit by hand gets a part out without its round.
    What `base` has on record was looked at as it went in, and an old build may not run any more in the sessions that the tests play now."""
    parts, now, out = read(root)["parts"], fingerprints(root), []
    before = json.loads(at(base, RECORD, root) or '{"parts": {}}')["parts"]
    fresh = {name for name, part in parts.items() if part["round"] not in (PENDING, DECIDED) and part != before.get(name)}
    out += [f'::error file={RECORD}::"{name}" can\'t go out by a decision, only by a won round' for name, part in parts.items() if part["round"] == DECIDED and name != DEFAULTS]
    builds = {page: build_of(page, root) for page in sorted({parts[name]["round"] for name in fresh})}
    then = {page: measured(build, root) for page, build in builds.items()}
    for name, print_ in now.items():
        part = parts.get(name, {})
        if part.get("fingerprint") != print_:
            out.append(f'::error file={RECORD}::"{name}" isn\'t what is on record')
        elif name in fresh and (part.get("build"), then[part["round"]].get(name)) != (builds[part["round"]], print_):
            out.append(f'::error file={RECORD}::"{name}" isn\'t what {part["round"]} measured')
        elif name in fresh and not judged(part["round"], name, root):
            out.append(f'::error file={RECORD}::{part["round"]} didn\'t judge "{name}"')
    return out


def unready(root: Path = ROOT) -> list[str]:
    """What the changelog and the testing page still lack for a release: its own heading, and results of the plugin as it is now."""
    out, changes, page = [], root / "CHANGELOG.md", root / TESTING
    if changes.is_file() and "\n## Unreleased\n" in changes.read_text(encoding="utf-8"):
        out.append("::error file=CHANGELOG.md::CHANGELOG.md still has `## Unreleased`")
    if page.is_file():
        ran = RAN_AT.search(page.read_text(encoding="utf-8"))
        done = ran and subprocess.run(["git", "diff", "--quiet", ran[1], "HEAD", "--", PLUGIN, f":(exclude){PLUGIN}/README.md"], cwd=root, capture_output=True).returncode
        if done != 0:
            said = "it doesn't say at which commit CI ran" if not ran else f"the latest results are of {ran[1]}, and the plugin has changed since" if done == 1 else f"{ran[1]}, where CI ran, isn't in this repository"
            out.append(f"::error file={TESTING}::{said}")
    return out


def version(ref: str, root: Path = ROOT) -> str:
    manifest = at(ref, MANIFEST, root)
    if manifest is None:
        raise SystemExit(f"{ref} has no {MANIFEST} in this repository")
    return json.loads(manifest)["version"]


def release(base: str, root: Path = ROOT) -> str:
    """Stops a release that has something waiting. The merge of a new version into `main` is the release (docs/RELEASING.md)."""
    old, new = version(base, root), version("HEAD", root)
    if old == new:
        # A later release takes what is on record then for looked at.
        if at(base, RECORD, root) != at("HEAD", RECORD, root) and (found := untrue(base, root)):
            raise SystemExit("\n".join([*found, "No release, but the next one goes by this record. Only tools/won.py writes it."]))
        return f"No release: the version is still {new}."
    found = [*waiting(root), *untrue(base, root), *unready(root)]
    if found:
        raise SystemExit("\n".join([*found, f"Version {new} can't go out like this. docs/STRATEGY.md says what a protected part needs, and docs/RELEASING.md what a release does."]))
    chosen = read(root)["parts"].get(DEFAULTS, {})
    but = f", but for the {DEFAULTS}, which no round judged ({chosen['why']})" if chosen.get("round") == DECIDED else ""
    return f"Version {new} can go out: each protected part is as its won round measured it{but}, the latest results are of this plugin, and no page has a place left to fill."


def state(root: Path = ROOT) -> str:
    parts, now = read(root)["parts"], fingerprints(root)
    rows = [(name, "as on record" if now.get(name) == part["fingerprint"] else "CHANGED", f"{part['round']}: {part.get('why', '')}" if part["round"] in (PENDING, DECIDED) else part["round"])
            for name, part in parts.items()]
    return "\n".join(f"{name:<22}{stands:<14}{round_}" for name, stands, round_ in rows)


def main(args: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="won", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    one = parser.add_mutually_exclusive_group()
    one.add_argument("--renew", metavar="PAGE", help="the result page of the round that won")
    one.add_argument("--pending", metavar="WHY", help="what is tried, in a few words")
    one.add_argument("--decided", metavar="WHY", help="who decided on other option defaults, and why")
    one.add_argument("--release", metavar="BASE", help="the branch the release merges into, such as origin/main")
    asked = parser.parse_args(args)
    if asked.renew is not None:
        print(renew(asked.renew))
    elif asked.pending is not None:
        print(pend(asked.pending))
    elif asked.decided is not None:
        print(decide(asked.decided))
    elif asked.release is not None:
        print(release(asked.release))
    else:
        print(state())


if __name__ == "__main__":
    main()
