"""publish.py OUT CLONE: writes the finished round in the results folder OUT into the repository at CLONE, on the branch that is checked out there: bench/agents/ (the rule, the
records, the scripts), the round's page in docs/ with the words that pagewords.py had for this outcome, a test, and the lines that name the two. It commits nothing.
It stops before the round is over, where a line that it needs isn't there exactly once, and where the published records don't give the frozen reading word for word. No paid call.
Of the other pages it changes the lists of pages and of rounds, and the sentence in docs/BENCHMARK_FABLE_5.2.md that no round has measured this. What README.md, the site and the rest say of this round is written by hand."""
import csv, datetime, difflib, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import conf, pagewords  # noqa: E401,E402

BESIDE = "docs/BENCHMARK_FABLE_5.2.md"  # the new page stands before this one in the list of pages
NO_ROUND = "No round has measured that in a Fable session."
MACHINE = re.compile(rb"/(?:Users|home)/(?!runner\b)[a-z]\w+/|/private/(?:tmp|var)/\w+-\d|scratch[p]ad|sk-an[t]-|[0-9a-f]{8}-[0-9a-f]{4}-|\b[0-9a-f]{32}\b|[\w.+-]+@[\w-]+\.\w")
TOKENS = ("input", "cache_write_1h", "cache_write_5m", "cache_read", "output")


def stop(why: str):
    sys.exit(f"STOPPED, and CLONE may be half changed (git -C CLONE status): {why}")


def python(*args, cwd=None, **env):
    done = subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True, text=True, encoding="utf-8", cwd=cwd, env={**{k: v for k, v in os.environ.items() if k in conf.SMALL and k != conf.LOGIN}, **env})
    return done.returncode, done.stdout, done.stderr


def digest(folder: Path, names: list) -> str:
    """As step.digest() has it."""
    out = hashlib.sha256()
    for p in sorted(folder / n for n in names):
        out.update(p.relative_to(folder).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return out.hexdigest()[:16]


# ---------------------------------------------------------------- the records and the scripts

def lines(path: Path) -> list:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").split("\n") if x.strip()] if path.is_file() else []


def rows(out: Path) -> list:
    """Every run, the ones that count first, each once."""
    seen = {}
    for name in conf.CEILING:
        for folder in ("rows", "aside"):
            for r in lines(out / folder / f"{name}.jsonl"):
                seen.setdefault((name, r["task"], r["arm"], r["run"]) if folder == "rows" else r["id"], r)
    return list(seen.values())


def run_line(r: dict) -> dict:
    """A run as a line of runs.csv: counts, costs and grades, and nothing that it said or wrote."""
    turns, grade, spec = r.get("turns") or [], r.get("grade") or {}, conf.tasks()[r["task"]]
    flag = lambda v: "" if v is None else int(bool(v))  # noqa: E731
    load = lambda v: "/".join(map(repr, v)) if v else ""  # noqa: E731
    denied, score, at = [t.get("denied") or 0 for t in turns], grade.get("score") or {}, r.get("started_at") or ""
    return {"step": r["step"], "task": r["task"], "side": r["arm"], "run": r["run"] if r.get("run") is not None else "", "aside": r.get("aside") or "", "usd": repr(r["usd"]),
            "usd_gap": repr(max((t["usd_gap"] for t in turns if t.get("usd_gap") is not None), default="")).strip("'"), "sessions": " ".join({"dear": "price", "stop": "stopped"}.get(t["ended_by"], t["ended_by"]) or "end" for t in turns),
            "session_seconds": " ".join(str(t["seconds"]) for t in turns), "left": " ".join(str(len(t.get("left") or [])) for t in turns), "price_limit": f"{r.get('most_usd', spec['most'][(r.get('arm') or 'x-fable').split('-')[1]]):g}",
            "visible_ok": flag(r.get("visible_ok")), "grade": grade.get("verdict") or "", "found": score.get("found", ""), "of": score.get("of", ""), "stray": score.get("stray", ""), "solved": flag(r.get("solved")),
            "agents": r.get("agents", ""), "refused": sum(d if isinstance(d, int) else len(d) for d in denied) if turns else "", "thin": int(bool(r.get("thin"))), "seconds": r.get("seconds", ""),
            "load_start": load(r.get("load_start")), "load_end": load(r.get("load_end")), "started_at": f"{at[:16]}Z" if at else "", "order": " ".join(r.get("order") or []), "rules_hash": r.get("rules_hash") or ""}


def talks(r: dict) -> list:
    """The main conversation and each agent of a run as lines of conversations.csv."""
    return [{"step": r["step"], "task": r["task"], "side": r["arm"], "run": r["run"], "who": w["who"], "kind": w.get("kind") or "", "model": "+".join(w["models"]), "effort": "+".join(w["efforts"]), "requests": w["requests"],
             **{k: (w.get("tokens") or {}).get(k, 0) for k in TOKENS}, "usd": repr(w["usd"])} for w in r.get("who") or []]


def sheet(path: Path, table: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, list(table[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(table)


def scripts(code: Path, to: Path) -> int:
    """Copies the frozen files without the folders of this machine, and says how many lines that changed. The rule and the commands stay as they are."""
    changed = 0
    for name in conf.FROZEN:
        old = (code / name).read_text(encoding="utf-8")
        new = old
        if name == "conf.py":
            for a, b in ((r'^REPO = Path\("[^"]+"\)$', 'REPO = Path("/path/to/your/clone")  # the folder of your clone of this repository'), (r'^NEW = "[^"]+"  #', 'NEW = "/path/to/the/five/other/tasks"  #'),
                         (r'^ANSWERS = \["[^"]+", ', "ANSWERS = ["), (r'str\(REPO\), "/private/tmp/[^"]+", ', "str(REPO), ")):
                new, n = re.subn(a, b, new, flags=re.M)
                if n != 1:
                    stop(f"conf.py has {n} places like {a}")
        if name == "test_bench_agents.py":
            continue  # it goes to tests/
        changed += sum(line.startswith("+") and not line.startswith("+++") for line in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm=""))
        (to / name).parent.mkdir(exist_ok=True)
        (to / name).write_text(new, encoding="utf-8")
        shutil.copymode(code / name, to / name)
    return changed


# ---------------------------------------------------------------- the clone

def part(page: Path, old: str, new: str) -> None:
    text = page.read_text(encoding="utf-8")
    if text.count(old) != 1:
        stop(f"{page.name} has this {text.count(old)} times: {old[:120]!r}")
    page.write_text(text.replace(old, new), encoding="utf-8")


def spoken(days: list) -> tuple:
    """The days of the runs in words, and the last one's month."""
    a, b = (datetime.date.fromisoformat(d) for d in days)
    day = lambda d, year=True: f"{d.day} {d:%B}" + f" {d.year}" * year  # noqa: E731
    first = f"{a.day}" if (a.year, a.month) == (b.year, b.month) else day(a, a.year != b.year)
    return f"on {day(b)}" if a == b else f"on {first} and {day(b)}" if (b - a).days == 1 else f"from {first} to {day(b)}", b


def main(out: str, clone: str) -> int:
    out, clone = Path(out).resolve(), Path(clone).resolve()
    code, to = out / "code", clone / pagewords.FOLDER
    git = lambda *a: subprocess.run(["git", "-C", str(clone), *a], capture_output=True, text=True).stdout.strip()  # noqa: E731
    if not (clone / "tools/won.py").is_file() or git("status", "--porcelain"):
        sys.exit("CLONE is no clone of the repository, or it has changes that aren't committed")
    if to.exists():
        sys.exit(f"{pagewords.FOLDER} is there already")
    frozen = json.loads((out / "FROZEN.json").read_text())
    if (frozen["rules_hash"], frozen["code_hash"]) != (digest(code, ["RULES.md"]), digest(code, conf.FROZEN)):
        sys.exit(f"the files in {code} aren't the frozen ones")
    failed, reading, wrong = python(code / "read.py", REAL_OUT=str(out))
    if failed or "\nVERDICT  Model Router" not in reading:
        sys.exit("the round isn't over, so there is no page yet: " + (reading + wrong)[-400:])

    to.mkdir()
    changed = scripts(code, to)
    (to / "FROZEN.json").write_text(json.dumps(frozen, indent=1) + "\n", encoding="utf-8")
    shutil.copy(code / "test_bench_agents.py", clone / "tests")
    found = rows(out)
    sheet(to / "runs.csv", [run_line(r) for r in found])
    sheet(to / "conversations.csv", [one for r in found if not r.get("aside") for one in talks(r)])

    # the published records have to give the frozen reading, but for the gate
    failed, again, wrong = python(to / "recount.py")
    if failed:
        stop(f"recount.py: {wrong[-900:]}")
    cut = lambda text: text[text.index("main: "):].split("\nbeside the rule's words", 1)[0].rstrip().splitlines()  # noqa: E731
    odd = [x for x in difflib.unified_diff(cut(reading), cut(again), lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]
    if odd:
        stop("the records don't give the frozen reading again:\n" + "\n".join(odd[:12]))
    f = json.loads(python(to / "recount.py", "json")[1])

    date, last = spoken(f["days"])
    title, page = f"Benchmark on Fable 5.2 and Opus 5.6, {last:%B %Y}", f"docs/BENCHMARK_FABLE_5.2_AND_OPUS_5.6_{last:%Y-%m}.md"
    text = pagewords.page(f, {"title": title, "date": date, "commit": frozen["commit"], "claude": frozen["claude"], "lines": changed})
    (clone / page).write_text(text, encoding="utf-8")
    whole = " ".join(text.split())
    for one in [s for said in f["said"].values() for s in said]:
        if one not in whole:
            stop(f"the page lacks a sentence of the rule: {one}")
    said, never = f["said"]["VERDICT"][0], re.findall(rf".{{0,40}}(?:{pagewords.FORBIDDEN[4:]}).{{0,20}}", text, re.I)
    if never:
        stop(f"the page says what the rule never says: {never}")
    if text.count("**What this round judged:** the guide for agents.") != 1 or ("Model Router won this benchmark" in whole) == ("Model Router didn't win this benchmark" in whole):
        stop("the page doesn't have what tools/won.py looks for, once")

    part(clone / "tools/docs_pages.py", f'    ("{BESIDE}"', f'    ("{page}", "{title}", "What did work with agents cost, and was it solved?", 3),\n    ("{BESIDE}"')
    part(clone / ".gitattributes", "bench/fable/*.csv linguist-generated\n", f"bench/fable/*.csv linguist-generated\n{pagewords.FOLDER}/*.csv linguist-generated\n")
    index = clone / "bench/README.md"
    row = re.search(r"^\| `fable/` \|.*\n", index.read_text(encoding="utf-8"), re.M)
    if not row:
        stop("bench/README.md has no row for `fable/`")
    part(index, row[0], row[0] + "| `agents/` | [The round on work with agents](#the-round-on-work-with-agents), in a Fable 5.2 and an Opus 5.6 session: its rule, records and scripts. |\n")
    section = re.sub(r"\{(page|lines)\}", lambda m: {"page": page, "lines": str(changed)}[m[1]], pagewords.SECTION)
    part(index, "\n## The round in a Fable session\n", f"\n{section.strip()}\n\n## The round in a Fable session\n")
    old = '        f"| [0.2.9]({OLD_ROUND})'  # the table of all rounds stands in a script
    part(clone / "bench/analyze.py", old, "".join(f"        {json.dumps(row)},\n" for row in pagewords.rows(f, page, f"{last:%B %Y}")) + old)
    beside = clone / BESIDE
    stale = beside.read_text(encoding="utf-8").count(NO_ROUND) == 1  # a sentence that this round makes untrue
    if stale:
        part(beside, NO_ROUND, f"[The round of {last:%B %Y}]({page.split('/')[-1]}) measured a newer build in a Fable session.")
    for args in (["tools/headline.py"], ["tools/docs_assets.py"], ["tools/headline.py", "--check"]):  # as step 4 in docs/STRATEGY.md has it
        failed, told, wrong = python(*args, cwd=clone)
        if failed:
            stop(f"{' '.join(args)}: {(told + wrong)[-600:]}")
    named = [p.relative_to(clone).as_posix() for p in [clone / page, *to.rglob("*")] if p.is_file() and MACHINE.search(p.read_bytes())]
    if named:
        stop(f"these name a folder of this machine, an id or an address: {named}")
    print(f"{said}\nwritten: {page}, {pagewords.FOLDER}/, tests/test_bench_agents.py, and lines in tools/docs_pages.py, bench/analyze.py (for docs/BENCHMARKS.md), bench/README.md and .gitattributes. Read the page before you commit it.")
    if not stale:
        print(f"look yourself: {BESIDE} no longer has the sentence \"{NO_ROUND}\", which this round makes untrue")
    ignored = git("ls-files", "--others", "--ignored", "--exclude-standard", pagewords.FOLDER)
    if ignored:
        print(f"Git ignores these files of the round, so add them with -f:\n{ignored}")
    if not f["why"]:
        print(f"next, on the day of the release: run.sh judged CLONE, then in the clone python3 tools/won.py --renew {page}, then the tests")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
