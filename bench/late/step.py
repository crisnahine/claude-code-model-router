"""The steps: what each has to run, who takes what, and what may start. run.sh calls it. `step.py work STEP` is one of the two processes side by side."""
import hashlib, json, os, random, shutil, signal, subprocess, sys, time
from pathlib import Path

import bases, conf, money, rule

ROWS, ASIDE = conf.OUT / "rows", conf.OUT / "aside"
RESERVE = 1.5  # a run starts only if this many times its expected price is left


def rows(step: str) -> list:
    """The runs that count, one for each task, base, model and number, the first that was written."""
    out = {}
    for r in money.lines(ROWS / f"{step}.jsonl"):
        out.setdefault((r["task"], r["base"], r["model"], r["run"]), r)
    return list(out.values())


# ---- what a step runs

def verdict(more: bool = False) -> dict:
    """The rule on what is in. Nobody prints it before `main` is whole."""
    main = {}
    for r in rows("main"):
        main.setdefault((r["task"], r["base"]), {})[r["model"]] = r["solved"]
    return rule.judge(main, {(r["task"], r["base"]): r["solved"] for r in rows("more")} if more else None)


def late(step: str, base: str) -> list:
    """The late prompts of a base as (task, model, number), in the order drawn by the seed."""
    rng = random.Random(f"{conf.SEED}{step}{base}")
    if step == "main":
        return rng.sample([(t, m, 0) for t in conf.LATE for m in conf.MODELS], len(conf.LATE) * len(conf.MODELS))
    stay = [t for t, b in verdict()["stay"] if b == base]
    return rng.sample([(t, "sonnet", 1) for t in sorted(stay)], len(stay))


def lacking(step: str, base: str) -> list:
    done = {(r["task"], r["base"], r["model"], r["run"]) for r in rows(step)}
    return [x for x in late(step, base) if (x[0], base, *x[1:]) not in done]


def whole(step: str) -> bool:
    return not any(lacking(step, b) for b in conf.BASES)


# ---- prices

def expected(base: str, task: str, model: str, cached: bool = False) -> float:
    """A fresh run's price and the conversation on top: read in every request, and written to the cache once unless an earlier copy left it there."""
    t, i = conf.task(task), 0 if model in ("base", "sonnet") else 1
    if model == "base":
        return t["usd"][0] + 10 * bases.size(base) * .1e-6
    size, (read, write) = bases.size(base) or 110_000, ((.1e-6, 4e-6), (.2e-6, 8e-6))[i]
    return t["usd"][i] + size * (t["requests"][i] * read + (0 if cached else write))


def forecast(step: str) -> tuple:
    """What the step still costs if the cache lasts from one copy to the next, and if every copy writes it anew."""
    low = high = 0.0
    for b in conf.BASES:
        left = lacking(step, b)
        for t in conf.BASES[b][len(bases.state(b)["prompts"]):]:
            low, high = low + expected(b, t, "base"), high + expected(b, t, "base")
        low += sum(expected(b, t, m, True) for t, m, _ in left) + sum(expected(b, t, m) - expected(b, t, m, True) for m in {m for _, m, _ in left} for t in [next(t for t, x, _ in left if x == m)])
        high += sum(expected(b, t, m) for t, m, _ in left)
    return low, high


# ---- taking a run, under the lock

def next_up(step: str, base: str):
    """(task, model or "base", number), or None when the base has nothing left."""
    left = lacking(step, base)
    if not left:
        return None
    ask = bases.next_prompt(base)
    if ask is False:
        raise SystemExit(f"base {base} holds {bases.size(base)} tokens after every prompt of the list, and {conf.LEAST} are asked for")
    return (ask, "base", len(bases.state(base)["prompts"])) if ask else left[0]


def claim(step: str):
    """The next run of a base that nobody works on, with its money set aside. None: nothing left to take. False: the money holds no more."""
    with money.locked():
        taken, poor = [h["base"] for h in money.holds().values()], False
        for base in conf.BASES:
            got = None if base in taken else next_up(step, base)
            if got:
                want = max(3 * conf.MARGIN, RESERVE * expected(base, *got[:2]))
                if money.left(step) >= want:
                    hold = money.Hold(step, f"{base}~{got[0]}", want, 0)
                    hold.set(base=base)
                    return (base, *got, hold)
                poor = True
        return False if poor else None


def trouble(step: str) -> str:
    """Why the step should stop for a look, or nothing. It says nothing about who solved what."""
    import loop
    since = os.environ.get("REAL_SINCE", "")
    bad = [r for r in money.lines(ASIDE / f"{step}.jsonl") if r["aside"] in (*loop.STOPS, "crashed") and r["started_at"] >= since]
    if len(bad) >= 3:
        return f"runs that are no result: {len(bad)} ({', '.join(sorted({r['aside'] for r in bad}))}), see {ASIDE / (step + '.jsonl')}"
    big = [f"base {b} holds {bases.size(b)} tokens" for b in conf.BASES if bases.size(b) > conf.MOST and bases.next_prompt(b) is None]
    if big and os.environ.get("REAL_LOOKED") != "ok":
        return f"{' and '.join(big)}, more than {conf.MOST}. With REAL_LOOKED=ok the step goes on"
    return ""


def work(step: str) -> int:
    import loop
    loop.listen()
    opts, end, tries = loop.options(), lambda: loop.told or loop.listen.orphan(), 0
    while not end():
        why = trouble(step)
        if why:
            print("stopped:", why)
            return 2
        got = claim(step)
        if not got:
            return 0 if got is None else 3
        base, name, who, n, hold = got
        try:
            row = loop.one(step, base, name, who, n, opts, hold)
        finally:
            hold.drop()
        print(f"{time.strftime('%H:%M')} base {base}, {name}: " + (f"set aside ({row['aside']})" if row["aside"] else "asked, and saved" if who == "base" else "a run is on record"), flush=True)  # no model and no price
        if row["aside"] in ("stopped", "ceiling"):
            return 143 if end() else 3
        if row["aside"] in loop.PASSES:
            if tries == conf.PAUSES:
                print(f"stopped: {name} still met a limit after {tries} pauses")
                return 2
            until = time.time() + conf.PAUSE * 2 ** tries
            tries += 1
            while time.time() < until and not end():
                time.sleep(min(1, max(0, until - time.time())))
        elif not row["aside"]:
            tries = 0
    return 143


# ---- after a kill

def settle() -> None:
    """What a killed process left: its session is ended, what it paid is put on record, and its hold goes. A run whose row or saved base was written counts;
    any other is no result, with the price its transcripts show."""
    import loop
    for path, h in money.holds().items():
        if money.alive(h):
            sys.exit(f"process {h['pid']} still works on {h['task']}: wait for it, or end it with kill -TERM {h['pid']}")
        id_, base, step = h.get("id"), h.get("base"), h["step"]
        if h.get("session") and h.get("session_born") and money.born(h["session"]) == h["session_born"]:  # the kill left claude running
            os.killpg(h["session"], signal.SIGKILL)
            time.sleep(.5)
        if id_ and id_ not in money.book():
            made = next((p for p in bases.state(base)["prompts"] if p["id"] == id_), None)
            row = next((r for f in (ROWS, ASIDE) for p in f.glob("*.jsonl") for r in money.lines(p) if r["id"] == id_), None)
            facts = {"id": id_, "step": step, "task": h["task"].split("~")[1], "base": base, "model": h.get("model"), "run": h.get("n")}
            log = conf.place(base) / "config/projects/run"
            if not (made or row) and not log.is_dir() and h.get("session_born"):
                print(f"{path} stays: its run left nothing to read a price from, so its ${h['run']:.2f} count as spent. Delete the file if nothing was paid.")
                continue
            with money.locked():
                if made and not row:
                    row = {**facts, **made, "aside": None, "solved": False}
                    money.add(ROWS / "bases.jsonl", row)
                if not row:
                    usd = loop.spent(log, loop.before(base))
                    row = {**facts, "aside": "killed", "usd": usd, "paid": usd + conf.MARGIN * bool(h.get("session_born")), "started_at": "", "who": loop.people(log, loop.before(base))}
                    money.add(ASIDE / f"{step}.jsonl", row)
                money.add(money.BOOK, {**{k: facts[k] for k in ("id", "step", "task", "base", "run")}, "usd": round(row["paid"], 6), "aside": row["aside"], "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
            print(f"a killed run of {facts['task']} is on record with what it had paid")
        path.unlink(missing_ok=True)
        bases.clear(base)


# ---- the frozen files

def digest(paths, base: Path) -> str:
    out = hashlib.sha256()
    for p in sorted(paths):
        out.update(p.relative_to(base).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return out.hexdigest()[:16]


def frozen_now() -> dict:
    tree, claude = conf.TREE.resolve(), Path(conf.CLAUDE[-1])
    return {"commit": conf.COMMIT, "rules_hash": digest([conf.HERE / "RULES.md"], conf.HERE), "code_hash": digest([conf.HERE / f for f in conf.FROZEN], conf.HERE), "claude": conf.VERSION,
            "claude_hash": hashlib.sha256(claude.read_bytes()).hexdigest()[:16] if claude.is_file() else None,
            "tree_hash": digest([p for p in tree.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"], tree)}


def ready() -> None:
    file = conf.OUT / "FROZEN.json"
    if not file.is_file() or json.loads(file.read_text()) != frozen_now():
        sys.exit("run the free step first: these files, or the copy of the tasks, aren't the ones it froze")
    if not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        sys.exit("no CLAUDE_CODE_OAUTH_TOKEN")
    said = subprocess.run([*conf.CLAUDE, "--version"], capture_output=True, text=True).stdout.split()[:1]
    if said != [conf.VERSION]:
        sys.exit(f"{conf.CLAUDE[-1]} says {said}, not {conf.VERSION}")


# ---- a step from its start to its end

def start(step: str) -> int:
    ready()
    settle()
    if step == "more":
        if not whole("main"):
            print("more not started: main isn't whole")
            return 1
        word = verdict()["word"]
        if word != rule.ONE:
            print("more not started: it is for one miss alone, and main ended otherwise. run.sh read has the result")
            return 1
    left = {b: lacking(step, b) for b in conf.BASES}
    many = sum(map(len, left.values()))
    if not many:
        print(f"{step} has nothing left to run")
        return 0
    (low, high), room = forecast(step), money.left(step)
    print(f"{step}: {many} runs left, about ${low:.0f} to ${high:.0f}; ${room:.2f} may be spent", flush=True)
    if high > room and not rows(step) and not any(bases.state(b)["prompts"] for b in conf.BASES):  # once it runs, the ceiling ends it, between two runs
        print(f"{step} not started: it could cost more than what is left")
        return 3
    env = {**os.environ, "REAL_SINCE": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}
    team = [subprocess.Popen([sys.executable, "-B", str(conf.HERE / "step.py"), "work", step], env=env) for _ in range(min(conf.AT_ONCE, sum(map(bool, left.values()))))]
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: [p.send_signal(signal.SIGTERM) for p in team if p.poll() is None])
    codes = [p.wait() for p in team]
    settle()
    lack = sum(len(lacking(step, b)) for b in conf.BASES)
    print(f"{step}: " + ("whole. run.sh read has the result" if not lack else f"{lack} runs still missing" + ("; the ceiling holds no more" if 3 in codes else "; the same command goes on from here"))
          + f". ${money.left(step):.2f} left for it")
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
            print(f"{s:5} ${sum(r['usd'] for r in paid if r['step'] == s):7.2f} spent, of it ${sum(r['usd'] for r in paid if r['step'] == s and r.get('aside')):.2f} on runs set aside")
        kept = sum(money.held(h, money.book()) for h in money.holds().values())
        print(f"all   ${sum(r['usd'] for r in paid):7.2f} spent of ${conf.TOTAL}, ${kept:.2f} set aside for runs at work or killed")
