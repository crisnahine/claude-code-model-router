"""The steps: what each has to run, who takes what, and what may start. run.sh calls it. `step.py work STEP` is one of the processes side by side."""
import fcntl, hashlib, json, os, random, re, shutil, signal, subprocess, sys, time
from pathlib import Path

import conf, money

ROWS, ASIDE = conf.OUT / "rows", conf.OUT / "aside"
PAUSED, LOAD = conf.OUT / "paused", conf.OUT / "load.json"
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
        return [(conf.GATE, [(a, 0, a == "plain-fable") for a in conf.ARMS])]
    rng = random.Random(conf.SEED)
    if step == "main":
        names = [t["name"] for part in (conf.TASKS, conf.HARD) for t in rng.sample(part, len(part))]
        out, n = [(t, [(a, 0, False) for a in order]) for t, order in zip(names, arm_orders(len(names)))], len(conf.TASKS)
        return out[:3] + out[n:] + out[3:n]  # a hard task takes hours, so it starts early; next_up() keeps the money of the others
    import read
    return [(t, [(f"{side}-{session}", n, False) for n in (1, 2) for side in rng.sample(["plain", "plugin"], 2)]) for t, session, _ in read.deciding()]


def lacking(step: str) -> list:
    done = {(r["task"], r["arm"], r["run"]) for r in rows(step)}
    return [(t, [x for x in runs if (t, x[0], x[1]) not in done]) for t, runs in groups(step) if any((t, x[0], x[1]) not in done for x in runs)]


# ---- prices

def expected(step: str, task: str, arm: str) -> float:
    """What that run cost in the round of 0.3.1."""
    return conf.tasks()[task]["usd"][arm]


def measured(step: str) -> float:
    """What the runs of a step cost against what was expected of them, all arms together. The gate's staged follow-up isn't part of the price."""
    done = [r for r in rows(step) if r["turns"]]
    return sum(r["turns"][0]["usd"] if step == "gate" else r["usd"] for r in done) / sum(expected(step, r["task"], r["arm"]) for r in done) if done else 1.0


def forecast(step: str) -> float:
    """The price of what the step still lacks. Once four runs of it are there, all arms together correct it."""
    return (measured(step) if len(rows(step)) >= 4 else 1.0) * sum(expected(step, t, a) for t, runs in lacking(step) for a, _, _ in runs)


# ---- taking a task, under the lock

def need(step: str, task: str, runs: list) -> tuple:
    """What to set aside for the next run and for the others of its task. The gate's take what they need from its ceiling as they go."""
    each = [expected(step, task, a) for a, _, _ in runs]
    return (1.0, 0.0) if step == "gate" else (max(1.5 * conf.MARGIN, RESERVE * each[0]), RESERVE * sum(each[1:]))


def next_up(step: str, taken: list):
    """The next task that nobody has and the money holds: (task, runs, its key, its money). None when nobody is needed any more, False when the money holds no more.
    A hard task starts only if what the others still need is left beside it."""
    hard, open_ = {t["name"] for t in conf.HARD} if step == "main" else set(), []
    for task, runs in lacking(step):
        key = f"{task}~{runs[0][0].split('-')[1]}" if step == "again" else task  # there a task can decide in both sessions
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


def hindered() -> str:
    """Why no run may start on this machine now, or nothing: the battery without mains, or the room on the disk."""
    said = subprocess.run(conf.POWER, capture_output=True, text=True).stdout
    level = re.search(r"(\d+)%", said)
    if "AC Power" not in said and (not level or int(level[1]) < conf.BATTERY):
        return f"no mains, and the battery is at {level[1] if level else '?'}% (under {conf.BATTERY}%)"
    free = min(shutil.disk_usage(p).free for p in (conf.OUT, "/tmp")) / 2 ** 30  # run.py works in /tmp
    return f"{free:.1f} GiB are free on the disk (under {conf.DISK})" if free < conf.DISK else ""


def gauge() -> list:
    """[seconds in truth, seconds of CPU time] of the fixed small job: how much of a core a process gets on this machine now."""
    return [round(float(x), 3) for x in subprocess.run(conf.GAUGE, capture_output=True, text=True, check=True).stdout.split()]


def overloaded(got: list) -> bool:
    return got[0] > conf.OVER * got[1]


def calm(rest, halt):
    """The figures of the small job that let a run start; it waits for as long as they don't. One process at a time measures, and while the machine is overloaded the others go by what
    that one found, so the wait has one line at its begin and one at its end. None when the step is told to end or to pause."""
    while not halt():
        left = conf.POLL
        with open(conf.OUT / "load.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                left = min(1, conf.POLL)
            else:
                was = json.loads(LOAD.read_text()) if LOAD.is_file() else {"busy": False, "next": 0}
                if time.time() >= was["next"]:
                    got = gauge()
                    if overloaded(got):
                        rest(conf.AGAIN)
                        if halt():
                            return None
                        got = gauge()
                    busy = overloaded(got)
                    LOAD.write_text(json.dumps({"busy": busy, "next": time.time() + conf.EACH if busy else 0, "got": got}))
                    if busy != was["busy"]:
                        print(f"{time.strftime('%H:%M')} " + ("the machine is overloaded" if busy else "the machine is free again") + f": a job of {got[1]:.2f} s of CPU time took {got[0]:.2f} s. "
                              + (f"No run starts; the next try is in {conf.EACH} s" if busy else "Runs start again"), flush=True)
                    if not busy:
                        return got
        rest(left)
    return None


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
                return f"one side started no agent on {', '.join(idle)}: see `agents` in {ROWS / 'main.jsonl'}. With REAL_LOOKED=ok the step goes on"
    return ""


def fit(rest, halt):
    """The figures of the small job, once a run may start: with mains or charge, with room on the disk, and on a machine that isn't overloaded. A line of text when mains or room
    are missing for too long, None when the step is told to end or to pause."""
    since = None
    while not halt():
        why = hindered()
        if why:
            since = since or time.time()
            if time.time() - since > conf.PATIENCE:
                return f"{why}, for {conf.PATIENCE / 60:.0f} minutes"
            rest(conf.POLL)
            continue
        since, load = None, calm(rest, halt)
        if load is None or not hindered():  # the wait for a free machine can be long
            return load
    return None


def work(step: str) -> int:
    import loop
    loop.listen()
    opts, end = loop.options(), lambda: loop.told or loop.listen.orphan()
    halt = lambda: end() or PAUSED.exists()  # noqa: E731
    def rest(seconds):
        until = time.time() + seconds
        while time.time() < until and not halt():
            time.sleep(min(1, max(0, until - time.time())))
    try:
        while not halt():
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
                    tries = 0
                    while True:
                        load = fit(rest, halt)
                        if isinstance(load, str):
                            print("stopped:", load)
                            return 4
                        if load is None:
                            return 143 if end() else 5
                        with money.locked():
                            run, others = need(step, task, runs[i:])
                            hold.set(run=0, rest=0)
                            free = money.left(step)
                            if free < run / (1 if step == "gate" else RESERVE):
                                hold.set(run=0)
                                print(f"{task}: the ceiling holds no more run")
                                return 3
                            hold.set(run=min(run, free), rest=max(0.0, min(others, free - run)))
                        row = loop.one(step, task, arm, n, opts, hold, [a for a, _, _ in runs], staged, load)
                        print(f"{time.strftime('%H:%M')} {task}: " + (f"set aside ({row['aside']})" if row["aside"] else "a run is on record"), flush=True)  # no arm and no price
                        if not row["aside"]:
                            break
                        if row["aside"] in ("stopped", "ceiling") or end():
                            return 143 if end() else 3
                        if row["aside"] in loop.PASSES:
                            if tries == conf.PAUSES:
                                print(f"stopped: {task} still met a limit after {tries} pauses")
                                return 2
                            rest(conf.PAUSE * 2 ** tries)
                            tries += 1
                        elif trouble(step):
                            print("stopped:", trouble(step))
                            return 2
            finally:
                hold.drop()
        return 143 if end() else 5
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
        if scratch.is_dir():
            loop.sweep(scratch)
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

def tasks_hash(folder: Path) -> str:
    """The hash of the 21 tasks in a folder of tasks: briefs, files, checks and solutions."""
    return digest([p for t in conf.tasks() for p in (folder / t).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"], folder)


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
    for f in (PAUSED, LOAD):  # an earlier start's
        f.unlink(missing_ok=True)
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
    if hindered():
        print(f"{step} not started: {hindered()}")
        return 4
    env = {**os.environ, "REAL_SINCE": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}
    many = 1 if step == "gate" else min(conf.AT_ONCE, len(left))
    team = [subprocess.Popen([sys.executable, "-B", str(conf.HERE / "step.py"), "work", step], env=env) for _ in range(many)]
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: [p.send_signal(signal.SIGTERM) for p in team if p.poll() is None])
    codes = [p.wait() for p in team]
    settle()
    lack = sum(len(r) for _, r in lacking(step))
    if PAUSED.exists() and lack:
        print("paused: the runs that were at work are finished, and no other was started")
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
    if what == "pause":
        at = [h for h in money.holds().values() if money.alive(h)]
        if at:
            PAUSED.touch()
        print(f"paused: no new run starts, and up to {len(at)} at work are finished. That can take as long as a run does. Then the same step goes on where it was" if at else "nothing is at work, so there is nothing to pause")
    if what == "left":
        paid = money.book().values()
        for s in conf.CEILING:
            print(f"{s:7} ${sum(r['usd'] for r in paid if r['step'] == s):7.2f} spent of ${conf.CEILING[s]}, of it ${sum(r['usd'] for r in paid if r['step'] == s and r.get('aside')):.2f} on runs set aside")
        kept = sum(money.held(h, money.book()) for h in money.holds().values())
        print(f"all     ${sum(r['usd'] for r in paid):7.2f} spent of ${conf.TOTAL}, ${kept:.2f} set aside for runs at work or killed")
