"""The steps: what each has to run, who takes what, and what may start. run.sh calls it. `step.py work STEP` is one of the processes side by side."""
import hashlib, json, os, random, shutil, signal, subprocess, sys, time
from pathlib import Path

import conf, money

ROWS, ASIDE = conf.OUT / "rows", conf.OUT / "aside"
RESERVE = 1.5  # a task starts only if this many times its expected price is left


def rows(step: str) -> list:
    """The runs that count, one for each task, arm and number, the first that was written."""
    out = {}
    for r in money.lines(ROWS / f"{step}.jsonl"):
        out.setdefault((r["task"], r["arm"], r["run"]), r)
    return list(out.values())


# ---- what a step runs

def arm_orders(n: int) -> list:
    """An order of the four arms for each task: every arm stands equally often in each place and follows each other arm equally often, in every four tasks."""
    a, b, c, d = conf.ARMS
    square, out, rng = [[a, b, d, c], [b, c, a, d], [c, d, b, a], [d, a, c, b]], [], random.Random(conf.SEED)
    while len(out) < n:
        out += rng.sample(square, 4)
    return out[:n]


def groups(step: str) -> list:
    """What belongs together, in the order drawn by the seed: (task, [(arm, run number, staged)])."""
    if step == "gate":
        return [(conf.GATE, [("plain-medium", 0, True), ("plain-xhigh", 0, False), ("plugin-xhigh", 0, False)])]
    rng = random.Random(conf.SEED)
    if step == "levels":
        return [(t["name"], [(a, n, False) for a in rng.sample(sorted(conf.LEVELS), 3)]) for n in range(conf.LEVEL_RUNS) for t in rng.sample(conf.LISTS, len(conf.LISTS))]
    if step == "main":
        names = [t["name"] for part in (conf.TASKS, conf.HARD) for t in rng.sample(part, len(part))]
        out, n = [(t, [(a, 0, False) for a in order]) for t, order in zip(names, arm_orders(len(names)))], len(conf.TASKS)
        return out[:3] + out[n:] + out[3:n]  # a hard task takes hours, so it starts early; next_up() keeps the money of the others
    import read
    return [(t, [(f"{side}-{effort}", n, False) for n in (1, 2) for side in rng.sample(["plain", "plugin"], 2)]) for t, effort, _ in read.deciding()]


def lacking(step: str) -> list:
    done = {(r["task"], r["arm"], r["run"]) for r in rows(step)}
    return [(t, [x for x in runs if (t, x[0], x[1]) not in done]) for t, runs in groups(step) if any((t, x[0], x[1]) not in done for x in runs)]


# ---- prices

def measured() -> dict:
    """What the gate found: its command against the stored price, xhigh against medium, and the plugin against plain at xhigh. None where a run was cut short."""
    got = {r["arm"]: r for r in rows("gate")}
    usd = {a: r["turns"][0]["usd"] for a, r in got.items() if r["turns"] and not r["turns"][0]["ended_by"]}  # the staged follow-up isn't part of the price
    base = conf.tasks()[conf.GATE]["usd"]
    return {"command": usd["plain-medium"] / base if "plain-medium" in usd else None,
            "xhigh": usd["plain-xhigh"] / usd["plain-medium"] if {"plain-xhigh", "plain-medium"} <= set(usd) else None,
            "plugin-xhigh": usd["plugin-xhigh"] / usd["plain-xhigh"] if {"plain-xhigh", "plugin-xhigh"} <= set(usd) else None}


def factors(as_measured: bool = False) -> dict:
    """What a run costs, in stored prices, by arm. One pair of runs is a rough measure, so it is averaged (geometric mean) with what was on file before."""
    m = {k: v for k, v in measured().items() if v}
    f = {k: (m[k] if as_measured else (m[k] * v) ** .5) if k in m else v for k, v in conf.ON_FILE.items()}
    c = f["command"]
    return {"plain-medium": c, "plugin-medium": c * f["plugin-medium"], "plain-xhigh": c * f["xhigh"], "plugin-xhigh": c * f["xhigh"] * f["plugin-xhigh"]}


def expected(step: str, task: str, arm: str, f: dict = None) -> float:
    if step == "levels":
        return next(t["usd"] for t in conf.LISTS if t["name"] == task) * conf.LEVELS[arm][1]
    return conf.tasks()[task]["usd"] * (f or factors())[arm] * (1.0 if step == "gate" else 1.07)  # 7 in 100 for work that is mended


def forecast(step: str, as_measured: bool = False) -> float:
    """The price of what the step still lacks. Once four runs of `main` are there, all arms together correct it."""
    f, scale = factors(as_measured), 1.0
    done = rows(step)
    if step == "main" and len(done) >= 4:
        scale = sum(r["usd"] for r in done) / sum(expected(step, r["task"], r["arm"], f) for r in done)
    return scale * sum(expected(step, t, a, f) for t, runs in lacking(step) for a, _, _ in runs)


# ---- taking a task, under the lock

def need(step: str, task: str, runs: list) -> tuple:
    """What to set aside for the next run and for the others of its task. The gate's take what they need from its ceiling as they go: what it asks is mostly seen
    before a run ends."""
    each = [expected(step, task, a) for a, _, _ in runs]
    return (1.0, 0.0) if step == "gate" else (max(1.5 * conf.MARGIN, RESERVE * each[0]), RESERVE * sum(each[1:]))


def next_up(step: str, taken: list):
    """The next task that nobody has and the money holds: (task, runs, its key, its money). None when nobody is needed any more, False when the money holds no more.
    A hard task starts only if what the others still need is left beside it."""
    hard, open_ = {t["name"] for t in conf.HARD} if step == "main" else set(), []
    for task, runs in lacking(step):
        key = f"{task}~{min(n for _, n, _ in runs)}" if step == "levels" else task
        if key not in taken:
            open_.append((task, runs, key, need(step, task, runs)))
    left, kept = money.left(step), sum(sum(money_) for t, _, _, money_ in open_ if t not in hard) / RESERVE
    for one in open_:
        if left >= sum(one[3]) + (kept if one[0] in hard else 0):
            return one
        if one[0] not in hard:
            return False
    return False if open_ else None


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
    if len(bad) >= (1 if step == "gate" else 3):
        return f"runs that are no result: {len(bad)} ({', '.join(sorted({r['aside'] for r in bad}))}), see {ASIDE / (step + '.jsonl')}"
    if step == "main" and os.environ.get("REAL_LOOKED") != "ok":
        for arm in conf.ARMS:
            idle = [r["task"] for r in rows(step) if r["arm"] == arm and not r["agents"]]
            if len(idle) >= 3:
                return f"{arm} started no agent on {', '.join(idle)}. With REAL_LOOKED=ok the step goes on"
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
                for i, (arm, n, staged) in enumerate(runs):
                    if end():
                        return 143
                    tries = 0
                    while True:
                        with money.locked():
                            run, rest = need(step, task, runs[i:])
                            hold.set(run=0, rest=0)
                            free = money.left(step)
                            if free < run / (1 if step == "gate" else RESERVE):
                                hold.set(run=0)
                                print(f"{task}: the ceiling holds no more run")
                                return 3
                            hold.set(run=min(run, free), rest=max(0.0, min(rest, free - run)))
                        most = max(conf.STOP_USD, 3 * expected(step, task, "plain-" + arm.split("-")[1])) if step != "levels" else conf.STOP_USD
                        row = loop.one(step, task, arm, n, opts, hold, [a for a, _, _ in runs], staged, most)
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
    import read
    if step in ("main", "again"):
        ok, why = read.gate()
        if not ok:
            sys.exit(f"{step} not started: the gate hasn't passed\n" + why)
    if step == "again" and not closed("main"):
        sys.exit("again not started: `main` isn't finished")
    left = lacking(step)
    if not left:
        print(f"{step} has nothing left to run")
        return 0
    price, room = forecast(step), money.left(step)
    print(f"{step}: {sum(len(r) for _, r in left)} runs left, about ${price:.0f}; ${room:.2f} may be spent")
    if price > room and not rows(step):  # once it runs, the ceiling ends it, between two tasks
        print(f"{step} not started: it would cost more than what is left")
        return 3
    env = {**os.environ, "REAL_SINCE": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}
    many = 1 if step == "gate" else min(conf.AT_ONCE, len(left))
    team = [subprocess.Popen([sys.executable, "-B", str(conf.HERE / "step.py"), "work", step], env=env) for _ in range(many)]
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: [p.send_signal(signal.SIGTERM) for p in team if p.poll() is None])
    codes = [p.wait() for p in team]
    settle()
    lack = sum(len(r) for _, r in lacking(step))
    print(f"{step}: " + ("whole" if not lack else f"{lack} runs still missing" + ("; the ceiling holds no more" if closed(step) else "; the same command goes on from here")) + f". ${money.left(step):.2f} left for it")
    if step == "gate":
        ok, why = read.gate()
        print(why)
        return 0 if ok else 1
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
