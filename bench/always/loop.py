"""One side's work on one task: a conversation of one prompt or more, each until it is solved as far as a person can see. A prompt gets up to two follow-ups in the same session,
and a task of one prompt after that one new session. It uses bench/run.py from the frozen tree for the start of a session, its sandbox, its reading and its grade, and keeps the
work folder open between sessions, which run.py doesn't."""
import collections, contextlib, datetime, json, os, re, shutil, signal, subprocess, sys, tempfile, time, uuid
from pathlib import Path

import conf, money

sys.path.insert(0, str(conf.TREE / "bench"))
import quality, run  # noqa: E401,E402
run.RUNS = conf.RUNS  # the same folder, unless this is a proof
SAME, NEW = 2, 1  # follow-ups in the same session, then new sessions
AGAIN = "This isn't done yet:\n\n{wrong}"
HANDED = "{brief}\n\nAn earlier session left this unfinished, and its work is in this folder. This is still wrong:\n\n{wrong}"
# Why a run is no result and yet tried again after a pause: these pass by themselves. Of any other kind three stop the step (step.trouble).
PASSES = ("limit", "network", "agent_limit")

told = []  # a signal, or the end of the process that started this one


def listen() -> None:
    parent = os.getppid()
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: told.append(signal.Signals(n).name))
    listen.orphan = lambda: os.getppid() != parent
listen.orphan = lambda: False


def builds() -> dict:
    """The frozen folder of each side that has a plugin."""
    return {s: conf.TREE / "builds" / s / "model-router" for s, x in conf.SIDES.items() if x.get("plugin")}


def options() -> dict:
    """What every session of this process gets. Each plugin is copied out of the home once, as run.py does, since a session can't read there."""
    with contextlib.suppress(ValueError, OSError):  # not a temp folder that hidden places cover, as one inside a Claude Code session is
        tempfile.tempdir = str(conf.OUT / "t") if conf.PROOF else os.confstr(65537)
    Path(tempfile.gettempdir()).mkdir(exist_ok=True)
    frozen, copies = json.loads((conf.OUT / "FROZEN.json").read_text()), {}
    for side, folder in builds().items():
        copies[side_key(side)] = run.freeze_plugin(folder)
        if copies[side_key(side)][1] != frozen["plugins"][side]:
            sys.exit(f"the plugin of {side} in {conf.TREE} isn't the frozen one")
    hidden = run.answer_paths(str(conf.OUT), *conf.ANSWERS)
    if conf.PROOF:  # a proof runs inside a folder that every paid run has hidden, and a rule against it would close the work folder too
        hidden = [h for h in hidden if Path(h).resolve() not in conf.RUNS.resolve().parents]
    return {"claude": conf.CLAUDE, "model": conf.OPUS, "budget": 1, "claude_version": conf.VERSION, "commit": frozen["commit"], "dirty": False, "managed": run.managed_settings(),
            "frozen": copies, "hidden": hidden, "hashes": frozen}


def side_key(side: str) -> str:
    """How run.py finds the copy of a side's plugin: it keeps one for each `patch` of a configuration, and here that only says whose it is."""
    return run.patch_key({"patch": [side]})


def base_env() -> dict:
    """The small environment of a session, written out: conf.py has thrown away everything else."""
    env = {k: os.environ[k] for k in conf.SMALL if k in os.environ}
    if conf.FAKE:
        env.update({k: v for k, v in os.environ.items() if k.startswith("FAKE")})
    if conf.API:
        env.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
        env.update(ANTHROPIC_API_KEY="none", ANTHROPIC_BASE_URL=conf.API, CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    return env


def starts_on(side: dict) -> dict:
    """The run's own settings.json. The effort stands under its model: Claude Code 2.1.358 passes over an `effortLevel` for all models in this file (settings-reference.md, and p_real)."""
    return {"model": side["model"], "modelSettings": {side["model"]: {"effortLevel": side["effort"]}}}


def command(prompt: str, side: dict, opts: dict, scratch: Path, resume: str = None) -> tuple:
    """The command of a session, its environment and what run.py calls its configuration. The settings are written anew for each, so every session of a run starts alike."""
    config = {"id": side["id"], "plugin": bool(side.get("plugin")), "model": side["model"], **({"patch": [side["id"]]} if side.get("plugin") else {})}
    cmd, env = run.command(prompt, config, {**opts, "config_dir": str(scratch / "config"), "scratch": str(scratch)}, base_env())
    at = cmd.index("--max-budget-usd")  # a session is told its budget, and a person's has none: session() minds the money instead
    del cmd[at:at + 2]
    at = cmd.index("--model")  # a model named here would be the person's pick, which a plugin leaves alone
    del cmd[at:at + 2]
    cmd[cmd.index("--setting-sources") + 1] = "user,project"  # the user's are the run's own folder, which holds nothing but this file
    (scratch / "config").mkdir(parents=True, exist_ok=True)
    (scratch / "config/settings.json").write_text(json.dumps(starts_on(side)))
    if side.get("options"):
        i = cmd.index("--settings") + 1
        cmd[i] = json.dumps({**json.loads(cmd[i]), "pluginConfigs": {"model-router@inline": {"options": side["options"]}}})
    at = cmd.index("--setting-sources")
    return cmd[:at] + (["--resume", resume] if resume else []) + ["--debug-file", str(scratch / "debug.txt")] + cmd[at:], env, config


def spent(folder: Path) -> float:
    """List price of every message in a run's transcripts, each once, also where a resumed session's file repeats an earlier one's."""
    usd = run.transcript_cost(folder)
    if usd is None and folder.is_dir():  # a model with no price: it counts as the dearest, so nothing runs on unseen
        seen_ = {i: m for p in folder.rglob("*.jsonl") for i, m in run._transcript_messages(p).items()}
        usd = sum(c if c is not None else run._message_usd({**m, "model": "claude-fable-5-1"}) for m in seen_.values() for c in [run._message_usd(m)])
    return usd or 0.0


def left_in(home: Path) -> dict:
    """This user's processes that work in a run's folder: PID and name. The session is over, so these are jobs that it started in groups of their own."""
    said = subprocess.run(["/usr/sbin/lsof", "-w", "-a", "-u", str(os.getuid()), "-d", "cwd", "-Fpcn"], capture_output=True, text=True, errors="replace").stdout
    out, pid, name, home = {}, None, "", os.path.realpath(home)
    for line in said.splitlines():
        if line[:1] == "p":
            pid = int(line[1:])
        elif line[:1] == "c":
            name = line[1:]
        elif line[:1] == "n" and pid != os.getpid() and (line[1:] == home or line[1:].startswith(home + "/")):
            out[pid] = name
    return out


def sweep(home: Path) -> list:
    """Ends what a session left at work in its run's folder, and names it. Such a job would load the machine for the runs of every side, as eight did on 2026-12-27."""
    names = []
    for sign, wait in ((signal.SIGTERM, 3), (signal.SIGKILL, 3)):
        jobs = left_in(home)
        names = names or sorted(jobs.values())
        for pid in jobs:
            with contextlib.suppress(OSError):
                os.kill(pid, sign)
        until = time.monotonic() + wait
        while jobs and time.monotonic() < until:
            time.sleep(.1)
            jobs = {p: n for p, n in jobs.items() if money.born(p)}
        if not jobs:
            break
    return names


def session(cmd: list, work: Path, env: dict, minutes: float, hold: money.Hold, most: float) -> tuple:
    """One start of claude, ended by itself, by its time ("time"), by what the run may cost at all ("dear"), by the ceiling ("ceiling") or by a signal ("stop")."""
    proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    hold.set(session=proc.pid, session_born=money.born(proc.pid))
    begin, why, folder = time.monotonic(), None, run.session_dir(env)
    while True:
        try:
            out, err = proc.communicate(timeout=conf.POLL)
            break
        except subprocess.TimeoutExpired:
            usd = spent(folder)
            why = ("stop" if told or listen.orphan() else "dear" if usd >= most else "ceiling" if not hold.enough(usd)
                   else "time" if time.monotonic() - begin > 60 * minutes else None)
            if why:
                run.end_session(proc)
                out, err = proc.communicate()
                break
    run.end_session(proc)  # a job it left in the background
    hold.set(session=None)
    return out, err, None if why else proc.returncode, why, round(time.monotonic() - begin)


def tests(task: dict, work: Path) -> list:
    """The shipped tests that fail on the work as it is, with what they print: those the brief names, and those that passed before."""
    shipped = task["dir"] / "repo"
    names = quality.shipped_tests(shipped)
    if not names:
        return []
    tmp = Path(tempfile.mkdtemp(prefix="mrbench-seen-", dir=run.runs_folder()))
    try:
        jail, _ = run.grade_sandbox(tmp)
        env = {**run.grading_env(dict(os.environ)), "TMPDIR": str(tmp)}
        found = quality.test_outcomes(shipped, work, task["brief"], tmp, jail, env)
        own = [t for t in names if f"rewrite {t}" in task["brief"]]  # the request asks for a new version of these, so theirs is the one that must pass
        bad = [t for t in [*found["tests_broken"], *(quality.named_in(names, task["brief"]) if found["visible_pass"] is False else [])] if t not in own] + own
        said, root = [], tmp / "after"
        for test in own:
            (root / test).unlink(missing_ok=True)
            if (work / test).is_file():
                shutil.copy(work / test, root / test)
        for test in bad:
            try:
                res = subprocess.run([*jail, sys.executable, "-I", "-c", quality.LAUNCHER, test[:-3].replace("/", "."), *quality._import_path(root, test)], cwd=root,
                                     env={**env, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, errors="replace", timeout=quality.TEST_TIMEOUT)
                if res.returncode or "OK" not in res.stderr or "Ran 0 tests" in res.stderr:
                    said.append(f"{test} fails:\n{res.stderr.strip()[-1500:]}")
            except subprocess.TimeoutExpired:
                said.append(f"{test} doesn't end within {quality.TEST_TIMEOUT} seconds.")
        return said
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def prompts(task: dict) -> list:
    """The prompts of a task in their order. A task with `prompts` in its task.json is a conversation: prompt N has check-N.py, and solution-N for the proofs, with the files that it
    changes. `pause` is how many minutes nobody types before it, and `answers` says that it asks for words alone, so that no file has to change. Any other task is one prompt."""
    many = task.get("prompts") or [{"check": "check.py", "solution": "solution", "brief": task["brief"]}]
    return [{"check": f"check-{i}.py", "solution": f"solution-{i}", "pause": 0, "answers": False, **p} for i, p in enumerate(many, 1)]


def as_it_was(task: dict, work: Path, scratch: Path, i: int) -> dict:
    """The task as the person sees it when they type prompt i: the folder as the prompts before left it. Of the tests there only the shipped ones count, each as it stands now."""
    at = scratch / f"before{i}"
    shutil.copytree(work, at / "repo", symlinks=True, ignore=run._uncopyable)
    own = set(quality.shipped_tests(at / "repo")) - set(quality.shipped_tests(task["dir"] / "repo"))
    if own:
        shutil.copytree(at / "repo", at / "tests/repo", symlinks=True)
        for t in own:
            (at / "tests/repo" / t).unlink()
    return {"dir": at, "tests": at / "tests" if own else at}


def asked_for(brief: str) -> list:
    return re.findall(r"Write ([\w.-]+\.json) in the repository root", brief)


def seen(task: dict, work: Path, result: dict, reply: str, why: str, minutes: float) -> list:
    """What the person at the keyboard sees is wrong, or nothing. The task's own check has no part in it: what only the check knows is no visible failure."""
    out = []
    if why == "time":
        out.append(f"You were stopped after {minutes:g} minutes, before you had finished.")
    elif result.get("is_error") or not reply.strip():
        out.append(f"The session ended without an answer ({result.get('subtype') or 'no result'}).")
    last = reply.strip().splitlines()[-1].strip(" *_`#") if reply.strip() else ""
    if last.upper().startswith("NOT DONE"):
        out.append(f"You said it isn't done: {last[:500]}")
    for name in asked_for(task["brief"]):
        try:
            json.loads((work / name).read_text(encoding="utf-8"))
        except FileNotFoundError:
            out.append(f"{name} isn't there.")
        except (OSError, ValueError) as exc:
            out.append(f"{name} can't be read as JSON: {exc}")
    if not asked_for(task["brief"]) and not task["answers"]:
        final = run.final_answer(task["dir"] / "repo", work, "")
        if not (final["files"] or final["removed"] or final["omitted"]):
            out.append("No file was changed.")
    return out + tests({**task, "dir": task["tests"]}, work)


KINDS = [("redo", r"^\s*redo:|\b(apply|make|mend) (the )?(\w+ )?(fix|fixes|corrections)\b|re-?work"), ("check", r"\b(re-?check|check|verif|confirm|refut|disprov|validat|double-check|re-?deriv|re-?comput)"),
         ("review", r"\b(review|audit|inspect|break the fix|look for defects|critique|requirements)"), ("cause", r"\b(cause|diagnos|investigat|root)"),
         ("build", r"\b(implement|build|write|migrat|move|port|refactor|fix|create|convert|add)"), ("work out", r"\b(work out|resolve|deriv|comput|extract|list|classif|determine|calculat|find|answers?|part)"),
         ("read", r"\b(read|search|explore|locate|map|summar)")]


def kind(description: str, brief: str) -> str:
    """What an agent was started for, by the first words that fit, in its description and else in the start of its brief."""
    for text in (description or "", (brief or "")[:400]):
        for name, words in KINDS:
            if re.search(words, text, re.I):
                return name
    return "other"


def _text(content) -> str:
    return content if isinstance(content, str) else "\n".join(b.get("text") or "" for b in content if isinstance(b, dict) and b.get("type") == "text") if isinstance(content, list) else ""


def people(folder: Path) -> list:
    """One record for each main conversation and each agent, from the transcripts alone: type, model, effort, tokens, cost, time and the kind of its brief.
    `each` has its requests: id, time, model, effort, dollars, tokens read from the cache. A message counts once, where it stands first, since a resumed session's file can repeat the one before it."""
    out, once = [], set()
    files = sorted(folder.rglob("*.jsonl"), key=lambda p: ("subagents" in p.parts, p.stat().st_mtime, p.name)) if folder.is_dir() else []
    for path in files:
        agent = "subagents" in path.parts
        try:
            meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8")) if agent else {}
        except (OSError, ValueError):
            meta = {}
        messages, efforts, whens, brief, reply, times, error = {}, {}, {}, None, "", [], None
        for when, entry in run._stamped(path):
            message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
            times.append(when)
            if entry.get("type") == "user":
                text = _text(message.get("content"))
                brief = text if brief is None and text else brief
            elif entry.get("type") == "assistant":
                error = _text(message.get("content"))[:300] if entry.get("isApiErrorMessage") else None
                reply = _text(message.get("content")) or reply
                if message.get("id") and isinstance(message.get("usage"), dict) and message.get("model") != "<synthetic>":
                    messages[message["id"]], efforts[message["id"]], whens[message["id"]] = message, entry.get("effort"), when
        mine = {k: m for k, m in messages.items() if k not in once}
        once |= set(mine)
        tokens, models = collections.Counter(), collections.Counter()
        for m in mine.values():
            u, hour = m["usage"], (m["usage"].get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
            tokens.update({"input": u.get("input_tokens") or 0, "cache_read": u.get("cache_read_input_tokens") or 0, "output": u.get("output_tokens") or 0,
                           "cache_write_5m": (u.get("cache_creation_input_tokens") or 0) - hour, "cache_write_1h": hour})
            models[m["model"]] += run._message_usd(m) or 0
        out.append({"who": "agent" if agent else "main", "id": path.stem.replace("agent-", ""), "type": meta.get("agentType") if agent else None,
                    "description": meta.get("description"), "kind": kind(meta.get("description"), brief) if agent else None, "asked_model": meta.get("model"), "asked_effort": meta.get("effort"),
                    "started_by": meta.get("parentAgentId") or ("main" if agent else None), "models": {k: round(v, 6) for k, v in models.items()},
                    "efforts": dict(collections.Counter(str(efforts[k]) for k in mine)), "requests": len(mine), "tokens": dict(tokens),
                    "cached_at_start": next((m["usage"].get("cache_read_input_tokens") or 0 for m in mine.values()), None), "usd": round(sum(models.values()), 6),
                    "began": min(times, default=None), "seconds": round(max(times) - min(times)) if times else None, "brief": (brief or "")[:4000], "reply": reply[-2000:],
                    "ended_on_error": error,
                    "each": [[k, whens[k], m["model"], str(efforts[k]), round(run._message_usd(m) or 0, 6), m["usage"].get("cache_read_input_tokens") or 0] for k, m in mine.items()]})
    return out


def not_a_result(row: dict, who: list, side: dict) -> str:
    """Why this session makes the run no result, or None: what run.py sets aside, and what only the transcripts show. A side with a plugin may run on what its plugin chooses."""
    reason = run.set_aside(row)
    if reason:
        return reason
    for w in who:
        if w["who"] == "agent" and w["ended_on_error"] and re.match(rf"\s*(?:{run._LIMIT_MESSAGE}|{run._NETWORK_MESSAGE}|{run._ACCOUNT_MESSAGE})", w["ended_on_error"]):
            return "agent_limit"
    main = [w for w in who if w["who"] == "main" and w["requests"] and not side.get("plugin")]
    if any(set(w["efforts"]) - {side["effort"]} for w in main):
        return "wrong_effort"
    if any(set(w["models"]) - {side["model"]} for w in main):
        return "wrong_model"
    return None


def grade(check: Path, work: Path, answer: Path):
    """A prompt's check on the work without the command's own file, which some checks would take for a change."""
    copy = Path(tempfile.mkdtemp(prefix="mrbench-work-", dir=run.runs_folder())) / "work"
    try:
        shutil.copytree(work, copy, symlinks=True, ignore=lambda d, names: [*run._uncopyable(d, names), *([".claude"] if Path(d) == work and ".claude" in names else [])])
        for _ in range(3):  # a check that a signal ended says nothing about the work, unless it ends so each time
            got = run.grade(check, copy, answer, 900)  # three times run.py's own limit: a busy machine mustn't fail a right answer
            if not re.fullmatch(r"the check exited -\d+", got.reason or ""):
                break
        return got
    finally:
        shutil.rmtree(copy.parent, ignore_errors=True)


def unseen(turns: list) -> float:
    """What Claude Code counts and no transcript shows, such as a request that a plugin makes for itself. A resumed session's total holds what came before."""
    out, so_far = {}, collections.Counter()
    for t in turns:
        id_, before = t["session"], so_far[t["session"]]
        so_far[id_] += t["usd"]
        if not isinstance(t["usd_told"], (int, float)) or t["ended_by"]:
            continue
        whole, alone = t["usd_told"] - so_far[id_], t["usd_told"] - t["usd"]
        out[id_] = max(out.get(id_, 0.0), whole) if not before or abs(whole) <= abs(alone) else out.get(id_, 0.0) + max(0.0, alone)
    return sum(max(0.0, v) for v in out.values())


OWN = re.compile(r"\$\.model\.complete \((?P<plugin>[^)]+)\): (?P<model>\S+) (?P<how>answered|\w+)")
SORTED = re.compile(r"the prompt was sorted as (\w+)")


def own(debug: Path) -> list:
    """The requests that a plugin made for itself in one session, in order, from Claude Code's debug file: [sort, model, answered or not, the word it was sorted as]. No transcript
    has them. One is a "sorting" where the plugin's next line says how the prompt was sorted, and "other" else, as the summary of a compaction is."""
    out = []
    for line in debug.read_text(encoding="utf-8", errors="replace").splitlines() if debug.is_file() else []:
        if m := OWN.search(line):
            out.append(["other", m["model"], m["how"] == "answered", None])
        elif (m := SORTED.search(line)) and out and out[-1][0] == "other":
            out[-1][0], out[-1][3] = "sorting", m[1]
    return out


def pause(minutes: float, scratch: Path, hold: money.Hold) -> bool:
    """Nobody types for so long, and then there is a place among the runs side by side. False when the step is told to end. In a proof the clock is made up: the time is written down,
    and nobody waits."""
    if conf.PROOF:
        clock = scratch / "clock"
        clock.write_text(str(60 * minutes + (float(clock.read_text()) if clock.is_file() else 0)))
        return True
    hold.set(asleep=True)
    until = time.time() + 60 * minutes  # not monotonic(), which stands still while the Mac sleeps
    while not (told or listen.orphan()):
        if time.time() >= until:
            with money.locked():
                if money.awake(hold.h["step"]) < conf.AT_ONCE:
                    hold.set(asleep=False)
                    return True
        time.sleep(min(conf.POLL, max(.1, until - time.time())))
    return False


def one(step: str, name: str, side_name: str, n: int, opts: dict, hold: money.Hold, load: list = None) -> dict:
    """The row of one side's work on one task, on record with its money whatever happened to it. `load` is what the fixed small job took just before."""
    spec, task = conf.tasks()[name], {t["id"]: t for t in run.load_tasks()}[name]
    side, asked, most = {"id": side_name, **conf.SIDES[side_name]}, prompts(task), spec.get("most") or conf.STOP_USD
    row = {"id": uuid.uuid4().hex, "step": step, "task": name, "side": side_name, "run": n, "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "claude_version": conf.VERSION, "commit": opts["hashes"]["commit"], "plugin_hash": opts["hashes"]["plugins"].get(side_name), "rules_hash": opts["hashes"]["rules_hash"],
           "code_hash": opts["hashes"]["code_hash"], "options": side.get("options"), "task_revision": task["revision"], "class": task["class"], "minutes": spec["minutes"], "most_usd": most,
           "turns": [], "prompts": [], "aside": None, "load_start": load, "load_end": None}
    scratch = Path(tempfile.mkdtemp(dir=run.runs_folder()))
    hold.set(id=row["id"], scratch=str(scratch), side=side_name, n=n, asleep=False)
    work, answer, resume, paid, known, over = scratch / "work", scratch / "answer.txt", None, 0.0, set(), None
    began = time.monotonic()
    try:
        shutil.copytree(task["dir"] / "repo", work)
        for i, p in enumerate(asked):
            first, here = len(row["turns"]), {"n": i + 1, "class": p.get("class") or task["class"], "pause": p["pause"], "solved": False, "failure": "not reached"}
            row["prompts"].append(here)
            if row["aside"] or over:  # a run that is over hands in nothing for the prompts that are left
                continue
            if p["pause"] and not pause(p["pause"], scratch, hold):
                row["aside"] = "stopped"
                continue
            now_ = {**task, **p, "dir": task["dir"], "tests": task["dir"]} if i == 0 else {**task, **p, **as_it_was(task, work, scratch, i)}
            wrong, reply = "", ""
            for how in ["first"] + ["same"] * SAME + ["new"] * (NEW if len(asked) == 1 else 0):
                prompt = {"first": p["brief"], "same": AGAIN.format(wrong=wrong), "new": HANDED.format(brief=p["brief"], wrong=wrong)}[how]
                if how == "same" and not resume:
                    continue
                cmd, env, config = command(prompt, side, opts, scratch, resume if how == "same" or i else None)
                if not run.plugin_intact(config, opts):
                    row["aside"] = "plugin_changed"
                    break
                (scratch / "debug.txt").unlink(missing_ok=True)
                out, err, code, why, seconds = session(cmd, work, env, spec["minutes"], hold, most)
                jobs = sweep(scratch)
                init, result, started, calls = run.read_stream(out)
                folder, resume = run.session_dir(env), init.get("session_id") or resume
                now, who = spent(folder), people(folder)
                reply = "\n\n".join(result.get("replies") or [])
                answer.write_text(reply, encoding="utf-8")
                told_usd = result.get("total_cost_usd")  # a resumed session's holds what came before, so both readings are looked at
                seen_usd = [now - paid, now - sum(t["usd"] for t in row["turns"] if t["session"] != resume)]
                gap = min((abs(told_usd - s) for s in seen_usd), default=None) if isinstance(told_usd, (int, float)) and not why else None
                facts = {"started_at": row["started_at"], "wall_ms": seconds * 1000, "exit_code": code, "stderr": err, "stopped_by": {"time": "timeout"}.get(why, why), "init": init,
                         "grade": {"verdict": "fail"}, "final_answer": None, "router": run.router_kept(env) if config["plugin"] else None, "agent_types": run.agent_types(env), "kept": None,
                         "agents_started": started, "agent_calls": calls, "api_retries": run.api_retries(out), "transcript_cost": now - paid}
                told_row = run.record(task, config, {**opts, "budget": 0}, result, facts)
                requests = sorted([e[1], w["who"], *e[2:]] for w in who for e in w["each"] if e[0] not in known)
                known |= {e[0] for w in who for e in w["each"]}
                row["turns"].append({"prompt": i + 1, "how": how, "session": resume, "started_on": init.get("model"), "usd": round(now - paid, 6), "usd_told": told_usd, "usd_gap": gap and round(gap, 6),
                                     "seconds": seconds, "ended_by": why, "left": jobs, "exit": code, "subtype": result.get("subtype"), "wrong": None, "api_retries": facts["api_retries"],
                                     "denied": told_row["permission_denials"], "reply": reply[-3000:], "requests": [r[1:] for r in requests], "own": own(scratch / "debug.txt")})
                paid = now
                row["aside"] = {"stop": "stopped", "ceiling": "ceiling"}.get(why) or not_a_result(told_row, who, side) or (None if run.plugin_intact(config, opts) else "plugin_changed")
                if row["aside"] or why == "dear":
                    over = why
                    break
                wrong = "\n\n".join(seen(now_, work, result, reply, why, spec["minutes"]))
                row["turns"][-1]["wrong"] = wrong or None
                if not wrong:
                    break
                if told or listen.orphan():
                    row["aside"] = "stopped"
                    break
            mine = row["turns"][first:]
            here.update(prompt_of(mine, unseen(row["turns"]) - unseen(row["turns"][:first])))
            here["final"] = run.final_answer(now_["dir"] / "repo", work, reply)
            if not row["aside"]:  # a run that is no result needs no grade
                graded = grade(task["dir"] / p["check"], work, answer)
                here["grade"], here["solved"] = graded._asdict(), here["visible_ok"] and graded.passed
                here["failure"] = None if here["solved"] else "hidden" if here["visible_ok"] else "seen"
                row["aside"] = "broken_check" if graded.verdict == "broken" else None
    except BaseException as exc:
        row["aside"], row["error"] = row["aside"] or "crashed", repr(exc)[:500]
        raise
    finally:
        if load and not (told or listen.orphan()):
            import step as steps
            with contextlib.suppress(Exception):  # whatever it says, the row and the money come first
                row["load_end"] = steps.gauge()
        folder = scratch / "config/projects/run"
        who = [{k: v for k, v in w.items() if k != "each"} for w in people(folder)]
        row["share"] = sum(p["solved"] for p in row["prompts"]) / len(asked)
        row["solved"], row["own"] = row["share"] == 1, own_of(row["turns"])
        row.update(who=who, agents=sum(w["who"] == "agent" for w in who), usd=round(spent(folder) + unseen(row["turns"]), 6), unseen=round(unseen(row["turns"]), 6),
                   seconds=sum(t["seconds"] for t in row["turns"]), whole_seconds=round(time.monotonic() - began))
        if row["agents"] and any(w["who"] == "agent" and not (w["type"] and w["models"] and w["efforts"] and w["seconds"] is not None) and not w["ended_on_error"] for w in who):
            row["thin"] = True  # an agent whose record lacks something
        # A session that was ended by force can have paid for a reply that is on no transcript.
        hold.pay(row["id"], row["usd"] + (conf.MARGIN if any(t["ended_by"] for t in row["turns"]) or row.get("error") else 0), task=name, side=side_name, run=n, aside=row["aside"])
        with money.locked():
            money.add(conf.OUT / ("aside" if row["aside"] else "rows") / f"{step}.jsonl", run.rowfile.redact(row))
        if folder.is_dir():
            run.keep_copy(folder, conf.OUT / "transcripts" / row["id"])
        hold.set(id=None, scratch=None, run=0)
        shutil.rmtree(scratch, ignore_errors=True)
    return row


def prompt_of(turns: list, unseen_: float) -> dict:
    """What a prompt's record says of the sessions it took: dollars with the plugin's own, seconds, what the person saw at the end, and what its conversation and its agents ran on."""
    last, main = turns[-1] if turns else {}, [r for t in turns for r in t["requests"] if r[0] == "main"]
    on = lambda who: dict(collections.Counter(f"{r[1]} at {r[2]}" for t in turns for r in t["requests"] if r[0] == who))  # noqa: E731
    ok = bool(last) and last["wrong"] is None and last["ended_by"] is None
    return {"usd": round(sum(t["usd"] for t in turns) + max(0.0, unseen_), 6), "seconds": sum(t["seconds"] for t in turns), "answers": len(turns), "visible_ok": ok,
            "mended_by": last.get("how") if ok and len(turns) > 1 else None, "ended_by": last.get("ended_by"), "ran_on": on("main"), "agents_on": on("agent"),
            "cached_at_start": main[0][4] if main else None, "failure": "seen" if last else "not reached"}


def own_of(turns: list) -> dict:
    """The plugin's own requests of a run by sort: how many, how many were answered, on which models, and the words that prompts were sorted as."""
    out = {}
    for sort, model, answered, word in (r for t in turns for r in t["own"]):
        s = out.setdefault(sort, {"n": 0, "answered": 0, "models": {}, "words": {}})
        s["n"], s["answered"], s["models"][model] = s["n"] + 1, s["answered"] + answered, s["models"].get(model, 0) + 1
        if word:
            s["words"][word] = s["words"].get(word, 0) + 1
    return out
