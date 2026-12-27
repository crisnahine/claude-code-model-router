"""The step: what it has to run, who takes what, what may start, and in a trial who is stopped after a round. run.sh calls it. `step.py work STEP` is one of the processes side by side."""
import fcntl, hashlib, json, os, random, re, shutil, signal, subprocess, sys, time
from pathlib import Path

import conf, money, rule

ROWS, ASIDE, LOOKS = conf.OUT / "rows", conf.OUT / "aside", conf.OUT / "looks.jsonl"
PAUSED, LOAD = conf.OUT / "paused", conf.OUT / "load.json"
RESERVE = 1.5  # a run starts only if this many times its expected price is left


def rows(step: str) -> list:
    """The runs that count, one for each task, side and number, the first that was written."""
    out = {}
    for r in money.lines(ROWS / f"{step}.jsonl"):
        out.setdefault((r["task"], r["side"], r["run"]), r)
    return list(out.values())


# ---- what a step runs

def groups(step: str = "main") -> list:
    """Each run in the order drawn by the seed: (task, side, run number). A round is every task once on every side, in an order of its own. All runs of a round are taken before the
    first of the next, so no side has its second run of a task before every side has its first."""
    rng, pairs = random.Random(conf.SEED), [(t["name"], s) for t in conf.TASKS for s in conf.SIDES]
    return [(t, s, n) for n in range(conf.NUMBERS["rounds"]) for t, s in rng.sample(pairs, len(pairs))]


def stopped() -> dict:
    """{side: the round after which it has no more runs}, from what each look at a complete round wrote down. Once no side is left that can be stopped, all of them end there."""
    out = {}
    for look in money.lines(LOOKS):
        out.update({s: look["round"] for s in look["stop"] if s not in out})
    can = conf.stoppable()
    if conf.USE == "trial" and can and all(s in out for s in can):
        out = {**dict.fromkeys(conf.SIDES, max(out[s] for s in can)), **out}
    return out


def lacking(step: str) -> list:
    done, ends = {(r["task"], r["side"], r["run"]) for r in rows(step)}, stopped()
    return [x for x in groups(step) if x not in done and x[2] < ends.get(x[1], conf.NUMBERS["rounds"])]


def blocks(step: str, rounds: int) -> dict:
    """{task: [{side: row}, one for each round]}, over the first so many rounds."""
    out = {t: [{} for _ in range(rounds)] for t in conf.tasks()}
    for r in rows(step):
        if r["run"] < rounds and r["task"] in out:
            out[r["task"]][r["run"]][r["side"]] = r
    return out


def looks(step: str) -> int:
    """How many rounds are complete. In a trial each new one is looked at once, by the rule, and what that says is written down. Call it under the lock."""
    left = [n for _, _, n in lacking(step)]
    whole = min(left, default=max((r["run"] + 1 for r in rows(step)), default=0))
    if conf.USE == "trial":
        for at in range(len(money.lines(LOOKS)) + 1, whole + 1):
            gone = stopped()
            stop = {s: why for s, why in rule.stops(blocks(step, at), at).items() if s not in gone} if at < conf.NUMBERS["rounds"] else {}
            money.add(LOOKS, {"round": at, "stop": stop, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "rules_hash": digest_text(conf.page())})
            print(f"{time.strftime('%H:%M')} round {at} is complete" + "".join(f"; {s} is stopped: {why}" for s, why in stop.items()) + f". run.sh read has the reading", flush=True)
    return whole


# ---- prices

def expected(step: str, task: str, side: str) -> float:
    return conf.tasks()[task]["usd"] * conf.SIDES[side]["share"]


def forecast(step: str) -> float:
    """The price of what the step still lacks. Once six runs are there, all sides together correct it."""
    done, scale = rows(step), 1.0
    if len(done) >= 6:
        scale = sum(r["usd"] for r in done) / sum(expected(step, r["task"], r["side"]) for r in done)
    return scale * sum(expected(step, t, s) for t, s, _ in lacking(step))


# ---- taking a run, under the lock

def need(step: str, task: str, side: str) -> float:
    """What to set aside for a run."""
    return max(1.5 * conf.MARGIN, RESERVE * expected(step, task, side))


def next_up(step: str, taken: list):
    """The next run that nobody has and the money holds: (task, side, number, its key, its money). None when nobody is needed any more, False when the money holds no more, "wait"
    while others work on the last runs of a trial's round, since that round says who runs in the next."""
    left, lack = money.left(step), lacking(step)
    now = [x for x in lack if conf.USE != "trial" or x[2] == min(n for _, _, n in lack)]
    for task, side, n in now:
        key = f"{task}~{side}~{n}"
        if key not in taken:
            want = need(step, task, side)
            return (task, side, n, key, want) if left >= want else False
    return "wait" if len(now) < len(lack) else None


def claim(step: str):
    """The next run with its money set aside; next_up() says what None, False and "wait" mean. "wait" also stands for: as many runs are at work as may be."""
    with money.locked():
        looks(step)
        got = next_up(step, [h["group"] for h in money.holds().values() if h["step"] == step and h.get("group")])
        if got == "wait" and not money.living(step):  # what is missing was a killed process's: the next start settles that
            return None
        if not got or got == "wait":
            return got
        if money.awake(step) >= conf.AT_ONCE:
            return "wait"
        task, side, n, key, usd = got
        hold = money.Hold(step, key, usd, 0)
        hold.set(group=key)
        return task, side, n, hold


def closed(step: str) -> bool:
    """Whether the step has nothing left to run: it is whole, or the money holds no other run while nobody works."""
    return not lacking(step) or bool(rows(step)) and not money.holds() and next_up(step, []) is False


def hindered() -> str:
    """Why no run may start on this machine now, or nothing: the battery without mains, or the room on the disk."""
    said = subprocess.run(conf.POWER, capture_output=True, text=True).stdout
    level = re.search(r"(\d+)%", said)
    if "AC Power" not in said and (not level or int(level[1]) < conf.BATTERY):
        return f"no mains, and the battery is at {level[1] if level else '?'}% (under {conf.BATTERY}%)"
    free = min(shutil.disk_usage(p).free for p in (conf.OUT, conf.RUNS.parent)) / 2 ** 30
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


def unsorted(step: str) -> list:
    """The runs that count of a side whose plugin is meant to sort prompts, and sorted none: no request of its own was sent."""
    return [r for r in rows(step) if conf.sorts(r["side"]) and not r["own"]]


def trouble(step: str) -> str:
    """Why the step should stop for a look, or nothing. It says nothing about cost or about who solved what."""
    import loop
    before = int(os.environ.get("REAL_BEFORE") or 0)  # how many runs were set aside before this start: whoever started it has looked at those
    bad = [r for r in money.lines(ASIDE / f"{step}.jsonl")[before:] if r["aside"] not in (*loop.PASSES, "stopped", "ceiling", "killed")]
    if len(bad) >= 3:
        return f"runs that are no result: {len(bad)} ({', '.join(sorted({r['aside'] for r in bad}))}), see {ASIDE / (step + '.jsonl')}"
    silent = unsorted(step)
    if len(silent) >= 3 and os.environ.get("REAL_LOOKED") != "ok":
        return f"{len(silent)} runs in which the plugin sorted nothing: {', '.join(r['id'] for r in silent[:5])}. With REAL_LOOKED=ok the step goes on"
    return ""


def work(step: str) -> int:
    import loop
    loop.listen()
    opts, end, since = loop.options(), lambda: loop.told or loop.listen.orphan(), None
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
            why = hindered()
            if why:
                since = since or time.time()
                if time.time() - since > conf.PATIENCE:
                    print(f"stopped: {why}, for {conf.PATIENCE / 60:.0f} minutes")
                    return 4
                rest(conf.POLL)
                continue
            since = None
            got = claim(step)
            if got == "wait":
                rest(conf.POLL)
                continue
            if not got:
                return 0 if got is None else 3
            task, side, n, hold = got
            tries = 0
            try:
                while True:
                    load = calm(rest, halt)
                    if load is None or hindered():  # the run goes back, and the loop above says why none starts
                        break
                    with money.locked():
                        hold.set(run=0, rest=0)
                        free, want = money.left(step), need(step, task, side)
                        if free < want / RESERVE:
                            print(f"{task}: the ceiling holds no more run")
                            return 3
                        hold.set(run=min(want, free))
                    row = loop.one(step, task, side, n, opts, hold, load)
                    print(f"{time.strftime('%H:%M')} {task}: " + (f"set aside ({row['aside']})" if row["aside"] else "a run is on record"), flush=True)  # no side and no price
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
        for folder, _ in opts["frozen"].values():
            shutil.rmtree(Path(folder).parent, ignore_errors=True)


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
                money.add(money.BOOK, {"id": id_, "step": h["step"], "usd": round(usd + conf.MARGIN, 6), "task": h["task"].split("~")[0], "side": h.get("side"), "run": h.get("n"), "aside": "killed"})
                money.add(ASIDE / f"{h['step']}.jsonl", {"id": id_, "step": h["step"], "task": h["task"].split("~")[0], "side": h.get("side"), "run": h.get("n"), "aside": "killed", "usd": usd,
                                                        "started_at": "", "who": [{k: v for k, v in w.items() if k != "each"} for w in loop.people(folder)]})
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


def digest_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def frozen_now() -> dict:
    sys.path.insert(0, str(conf.TREE / "bench"))
    import loop, run  # noqa: E401
    tree = conf.TREE.resolve()
    return {"use": conf.USE, "commit": conf.COMMIT, "plugins": {side: run.plugin_hash(folder) for side, folder in loop.builds().items()}, "rules_hash": digest_text(conf.page()),
            "code_hash": digest([conf.HERE / f for f in conf.FROZEN], conf.HERE), "claude": conf.VERSION,
            "claude_hash": hashlib.sha256(Path(conf.CLAUDE[-1]).read_bytes()).hexdigest()[:16] if Path(conf.CLAUDE[-1]).is_file() else None,
            "tree_hash": digest([p for p in tree.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"], tree)}


def ready() -> None:
    file = conf.OUT / "FROZEN.json"
    if not file.is_file() or json.loads(file.read_text()) != frozen_now():
        sys.exit("run the free step first: these files, or the copy of the plugin and the tasks, aren't the ones it froze")
    if not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") and not conf.API:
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
    with money.locked():
        looks(step)
    left = lacking(step)
    if not left:
        print(f"{step} has nothing left to run")
        return 0
    price, room = forecast(step), money.left(step)
    print(f"a {conf.USE}, {step}: {len(left)} runs left, about ${price:.0f}; ${room:.2f} may be spent")
    if price > room and not rows(step):  # once it runs, the ceiling ends it, between two runs
        print(f"{step} not started: it would cost more than what is left")
        return 3
    if hindered():
        print(f"{step} not started: {hindered()}")
        return 4
    env = {**os.environ, "REAL_BEFORE": str(len(money.lines(ASIDE / f"{step}.jsonl")))}
    import loop
    waits = any(p["pause"] for t in loop.run.load_tasks() if t["id"] in conf.tasks() for p in loop.prompts(t))
    many = min(conf.AT_ONCE * (2 if waits else 1), len(left))  # twice as many processes where runs wait for a cold cache, and never more than AT_ONCE at work
    team = [subprocess.Popen([sys.executable, "-B", str(conf.HERE / "step.py"), "work", step], env=env) for _ in range(many)]
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: [p.send_signal(signal.SIGTERM) for p in team if p.poll() is None])
    while any([p.poll() is None for p in team]):  # each is asked, so one that was killed is gone for the others too, and doesn't stay as a zombie
        time.sleep(.2)
    codes = [p.returncode for p in team]
    settle()
    with money.locked():
        looks(step)
    lack = len(lacking(step))
    if PAUSED.exists() and lack:
        print("paused: the runs that were at work are finished, and no other was started")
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
    if what == "pause":
        at = money.living("main")
        if at:
            PAUSED.touch()
        print(f"paused: no new run starts, and up to {len(at)} at work are finished. That can take as long as a run does. Then run.sh main goes on" if at else "nothing is at work, so there is nothing to pause")
    if what == "left":
        paid = money.book().values()
        for s in conf.CEILING:
            print(f"{s:7} ${sum(r['usd'] for r in paid if r['step'] == s):7.2f} spent of ${conf.CEILING[s]}, of it ${sum(r['usd'] for r in paid if r['step'] == s and r.get('aside')):.2f} on runs set aside")
        kept = sum(money.held(h, money.book()) for h in money.holds().values())
        print(f"all     ${sum(r['usd'] for r in paid):7.2f} spent of ${conf.TOTAL}, ${kept:.2f} set aside for runs at work or killed")
