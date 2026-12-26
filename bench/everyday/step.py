"""The steps: what each has to run, who takes what, and what may start. run.sh calls it. `step.py work STEP` is one of the processes side by side."""
import hashlib, itertools, json, os, random, shutil, signal, subprocess, sys, time
from pathlib import Path

import conf, money

ROWS, ASIDE = conf.OUT / "rows", conf.OUT / "aside"
RESERVE = 1.5  # a block of runs starts only if this many times its expected price is left


def rows(step: str) -> list:
    """The runs that count, one for each task, arm and number, the first that was written."""
    out = {}
    for r in money.lines(ROWS / f"{step}.jsonl"):
        out.setdefault((r["task"], r["arm"], r["run"]), r)
    return list(out.values())


# ---- what a step runs

def groups(step: str = "main") -> list:
    """What belongs together, in the order drawn by the seed: (task, [(arm, run number)]). A block is one task once in every arm, one after another. Every task has its
    first block before any has its second, and in every six blocks each of the six orders of the arms stands once."""
    rng, blocks, orders = random.Random(conf.SEED), [], []
    for n in range(conf.RUNS):
        blocks += [(t["name"], n) for t in rng.sample(conf.TASKS, len(conf.TASKS))]
    while len(orders) < len(blocks):
        orders += rng.sample(list(itertools.permutations(conf.ARMS)), 6)
    return [(t, [(a, n) for a in order]) for (t, n), order in zip(blocks, orders)]


def lacking(step: str) -> list:
    done = {(r["task"], r["arm"], r["run"]) for r in rows(step)}
    return [(t, [x for x in runs if (t, *x) not in done]) for t, runs in groups(step) if any((t, *x) not in done for x in runs)]


# ---- prices

def expected(step: str, task: str, arm: str) -> float:
    return conf.tasks()[task]["usd"] * conf.SHARE[arm]


def forecast(step: str) -> float:
    """The price of what the step still lacks. Once six runs are there, all arms together correct it."""
    done, scale = rows(step), 1.0
    if len(done) >= 6:
        scale = sum(r["usd"] for r in done) / sum(expected(step, r["task"], r["arm"]) for r in done)
    return scale * sum(expected(step, t, a) for t, runs in lacking(step) for a, _ in runs)


# ---- taking a task, under the lock

def need(step: str, task: str, runs: list) -> tuple:
    """What to set aside for the next run and for the others of its block."""
    each = [expected(step, task, a) for a, _ in runs]
    return max(1.5 * conf.MARGIN, RESERVE * each[0]), RESERVE * sum(each[1:])


def next_up(step: str, taken: list):
    """The next block that nobody has and the money holds: (task, runs, its key, its money). None when nobody is needed any more, False when the money holds no more."""
    left = money.left(step)
    for task, runs in lacking(step):
        key = f"{task}~{runs[0][1]}"
        if key not in taken:
            want = need(step, task, runs)
            return (task, runs, key, want) if left >= sum(want) else False
    return None


def claim(step: str):
    """The next task with its money set aside; next_up() says what None and False mean."""
    with money.locked():
        got = next_up(step, [h["group"] for h in money.holds().values() if h["step"] == step and h.get("group")])
        if not got:
            return got
        task, runs, key, (run, rest) = got
        hold = money.Hold(step, key, run, rest)
        hold.set(group=key)
        return task, runs, hold


def closed(step: str) -> bool:
    """Whether the step has nothing left to run: it is whole, or the money holds no other task while nobody works."""
    return not lacking(step) or bool(rows(step)) and not money.holds() and next_up(step, []) is False


def trouble(step: str) -> str:
    """Why the step should stop for a look, or nothing. It says nothing about cost or about who solved what."""
    import loop
    since = os.environ.get("REAL_SINCE", "")
    bad = [r for r in money.lines(ASIDE / f"{step}.jsonl") if r["aside"] in (*loop.STOPS, "crashed") and r["started_at"] >= since]
    if len(bad) >= 3:
        return f"runs that are no result: {len(bad)} ({', '.join(sorted({r['aside'] for r in bad}))}), see {ASIDE / (step + '.jsonl')}"
    silent = [r for r in rows(step) if conf.ARMS[r["arm"]].get("mains") and r["unseen"] <= 0]
    if len(silent) >= 3 and os.environ.get("REAL_LOOKED") != "ok":
        return f"{len(silent)} runs in which the plugin seems to have sorted nothing: {', '.join(r['id'] for r in silent[:5])}. With REAL_LOOKED=ok the step goes on"
    return ""


def work(step: str) -> int:
    import loop
    loop.listen()
    opts, end = loop.options(), lambda: loop.told or loop.listen.orphan()
    try:
        while not end():
            why = trouble(step)
            if why:
                print("stopped:", why)
                return 2
            got = claim(step)
            if not got:
                return 0 if got is None else 3
            task, runs, hold = got
            try:
                for i, (arm, n) in enumerate(runs):
                    if end():
                        return 143
                    tries = 0
                    while True:
                        with money.locked():
                            run, rest = need(step, task, runs[i:])
                            hold.set(run=0, rest=0)
                            free = money.left(step)
                            if free < run / RESERVE:
                                hold.set(run=0)
                                print(f"{task}: the ceiling holds no more run")
                                return 3
                            hold.set(run=min(run, free), rest=max(0.0, min(rest, free - run)))
                        row = loop.one(step, task, arm, n, opts, hold, [a for a, _ in runs])
                        print(f"{time.strftime('%H:%M')} {task}: " + (f"set aside ({row['aside']})" if row["aside"] else "a run is on record"), flush=True)  # no arm and no price
                        if not row["aside"]:
                            break
                        if row["aside"] in ("stopped", "ceiling") or end():
                            return 143 if end() else 3
                        if row["aside"] in loop.PASSES:
                            if tries == conf.PAUSES:
                                print(f"stopped: {task} still met a limit after {tries} pauses")
                                return 2
                            until = time.time() + conf.PAUSE * 2 ** tries
                            tries += 1
                            while time.time() < until and not end():
                                time.sleep(min(1, max(0, until - time.time())))
                        elif trouble(step):
                            print("stopped:", trouble(step))
                            return 2
                        if end():
                            return 143
            finally:
                hold.drop()
        return 143
    finally:
        shutil.rmtree(Path(opts["frozen"][next(iter(opts["frozen"]))][0]).parent, ignore_errors=True)


# ---- after a kill

def settle() -> None:
    """What a killed process left: its session is ended, what it paid is read from its transcripts and put on record as no result, and its hold goes."""
    import loop
    for path, h in money.holds().items():
        if money.alive(h):
            sys.exit(f"process {h['pid']} still works on {h['task']}: wait for it, or end it with kill -TERM {h['pid']}")
        id_, scratch = h.get("id"), Path(h.get("scratch") or "/nowhere")
        if h.get("session") and h.get("session_born") and money.born(h["session"]) == h["session_born"]:  # the kill left claude running
            os.killpg(h["session"], signal.SIGKILL)
            time.sleep(.5)
        if id_ and id_ not in money.book():
            if not scratch.is_dir():
                print(f"{path} stays: its run left nothing to read a price from, so its ${h['run']:.2f} count as spent. Delete the file if nothing was paid.")
                continue
            folder = scratch / "config/projects/run"
            usd = loop.spent(folder)
            with money.locked():
                money.add(money.BOOK, {"id": id_, "step": h["step"], "usd": round(usd + conf.MARGIN, 6), "task": h["task"], "arm": h.get("arm"), "run": h.get("n"), "aside": "killed"})
                money.add(ASIDE / f"{h['step']}.jsonl", {"id": id_, "step": h["step"], "task": h["task"].split("~")[0], "arm": h.get("arm"), "run": h.get("n"), "aside": "killed", "usd": usd,
                                                        "started_at": "", "who": loop.people(folder)})
            print(f"a killed run of {h['task']} is on record with what it had paid")
        path.unlink(missing_ok=True)
        if scratch.is_dir():
            shutil.rmtree(scratch, ignore_errors=True)


# ---- the frozen files

def digest(paths, base: Path) -> str:
    out = hashlib.sha256()
    for p in sorted(paths):
        out.update(p.relative_to(base).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return out.hexdigest()[:16]


def frozen_now() -> dict:
    sys.path.insert(0, str(conf.TREE / "bench"))
    import run
    tree = conf.TREE.resolve()
    return {"commit": conf.COMMIT, "plugin_hash": run.plugin_hash(tree / "plugins/model-router"), "rules_hash": digest([conf.HERE / "RULES.md"], conf.HERE),
            "code_hash": digest([conf.HERE / f for f in conf.FROZEN], conf.HERE), "claude": conf.VERSION,
            "claude_hash": hashlib.sha256(Path(conf.CLAUDE[0]).read_bytes()).hexdigest()[:16] if Path(conf.CLAUDE[0]).is_file() else None,
            "tree_hash": digest([p for p in tree.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"], tree)}


def ready() -> None:
    file = conf.OUT / "FROZEN.json"
    if not file.is_file() or json.loads(file.read_text()) != frozen_now():
        sys.exit("run the free step first: these files, or the copy of the plugin and the tasks, aren't the ones it froze")
    if not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        sys.exit("no CLAUDE_CODE_OAUTH_TOKEN")
    said = subprocess.run([*conf.CLAUDE, "--version"], capture_output=True, text=True).stdout.split()[:1]
    if said != [conf.VERSION]:
        sys.exit(f"{conf.CLAUDE[0]} says {said}, not {conf.VERSION}")


# ---- a step from its start to its end

def start(step: str) -> int:
    ready()
    settle()
    left = lacking(step)
    if not left:
        print(f"{step} has nothing left to run")
        return 0
    price, room = forecast(step), money.left(step)
    print(f"{step}: {sum(len(r) for _, r in left)} runs left, about ${price:.0f}; ${room:.2f} may be spent")
    if price > room and not rows(step):  # once it runs, the ceiling ends it, between two blocks
        print(f"{step} not started: it would cost more than what is left")
        return 3
    env = {**os.environ, "REAL_SINCE": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}
    many = min(conf.AT_ONCE, len(left))
    team = [subprocess.Popen([sys.executable, "-B", str(conf.HERE / "step.py"), "work", step], env=env) for _ in range(many)]
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: [p.send_signal(signal.SIGTERM) for p in team if p.poll() is None])
    codes = [p.wait() for p in team]
    settle()
    lack = sum(len(r) for _, r in lacking(step))
    print(f"{step}: " + ("whole" if not lack else f"{lack} runs still missing" + ("; the ceiling holds no more" if closed(step) else "; the same command goes on from here")) + f". ${money.left(step):.2f} left for it")
    return 0 if not lack else max((abs(c) for c in codes), default=1) or 1


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "work":
        sys.exit(work(sys.argv[2]))
    if what in conf.CEILING:
        sys.exit(start(what))
    if what == "settle":
        settle()
    if what == "left":
        paid = money.book().values()
        for s in conf.CEILING:
            print(f"{s:7} ${sum(r['usd'] for r in paid if r['step'] == s):7.2f} spent of ${conf.CEILING[s]}, of it ${sum(r['usd'] for r in paid if r['step'] == s and r.get('aside')):.2f} on runs set aside")
        kept = sum(money.held(h, money.book()) for h in money.holds().values())
        print(f"all     ${sum(r['usd'] for r in paid):7.2f} spent of ${conf.TOTAL}, ${kept:.2f} set aside for runs at work or killed")
