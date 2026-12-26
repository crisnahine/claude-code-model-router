"""One arm's work on one task until it is solved: the request, up to two follow-ups in the same session, one new session. It uses bench/run.py from the
frozen tree for the start of a session, its sandbox, its reading and its grade, and keeps the work folder open between sessions, which run.py doesn't."""
import collections, contextlib, datetime, json, os, re, shutil, signal, subprocess, sys, tempfile, time, uuid
from pathlib import Path

import conf, money

sys.path.insert(0, str(conf.TREE / "bench"))
import quality, run  # noqa: E401,E402

SAME, NEW = 2, 1  # follow-ups in the same session, then new sessions
AGAIN = "This isn't done yet:\n\n{wrong}"
HANDED = "{brief}\n\nAn earlier session left this unfinished, and its work is in this folder. This is still wrong:\n\n{wrong}"
# Why a run is no result. The first kind passes, so it is tried again after a pause. Three of the second kind in a row stop the step.
PASSES = ("limit", "network", "agent_limit")
STOPS = (*run.NO_RETRY, "wrong_effort", "wrong_model", "plugin_changed", "broken_check")


class Stop(Exception):
    """The step is told to end, or its ceiling is reached."""


told = []  # a signal, or the end of the process that started this one


def listen() -> None:
    parent = os.getppid()
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: told.append(signal.Signals(n).name))
    listen.orphan = lambda: os.getppid() != parent
listen.orphan = lambda: False


def options() -> dict:
    """What every session of this process gets. The plugin is copied out of the home once, as run.py does, since a session can't read there."""
    with contextlib.suppress(ValueError, OSError):  # not a temp folder that hidden places cover, as one inside a Claude Code session is
        tempfile.tempdir = os.confstr(65537)
    folder, digest = run.freeze_plugin()
    frozen = json.loads((conf.OUT / "FROZEN.json").read_text())
    if digest != frozen["plugin_hash"]:
        sys.exit(f"the plugin in {conf.TREE} isn't the frozen one")
    return {"claude": conf.CLAUDE, "model": conf.MODEL, "budget": 1, "claude_version": conf.VERSION, "commit": frozen["commit"], "dirty": False, "managed": run.managed_settings(),
            "frozen": {run.patch_key({}): (folder, digest)}, "hidden": run.answer_paths(str(conf.OUT), *conf.ANSWERS), "hashes": frozen}


def base_env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("REAL_") and k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN") and (conf.FAKE or not k.startswith("FAKE"))}


def command(prompt: str, arm: dict, opts: dict, scratch: Path, resume: str = None) -> tuple:
    config = {"id": arm["id"], "plugin": arm["plugin"], **({"effort": arm["effort"]} if arm["effort"] else {}), "model": arm.get("model", conf.MODEL)}
    cmd, env = run.command(prompt, config, {**opts, "model": conf.MODEL, "config_dir": str(scratch / "config"), "scratch": str(scratch)}, base_env())
    at = cmd.index("--max-budget-usd")  # a session is told its budget, and a person's has none: watch() minds the money instead
    del cmd[at:at + 2]
    extra = ["--resume", resume] if resume else []
    if arm.get("options"):
        i = cmd.index("--settings") + 1
        cmd[i] = json.dumps({**json.loads(cmd[i]), "pluginConfigs": {"model-router@inline": {"options": arm["options"]}}})
    at = cmd.index("--setting-sources")
    return cmd[:at] + extra + cmd[at:], env, config


def spent(folder: Path) -> float:
    """List price of every message in a run's transcripts, each once, also where a resumed session's file repeats an earlier one's."""
    usd = run.transcript_cost(folder)
    if usd is None and folder.is_dir():  # a model with no price: it counts as the dearest, so nothing runs on unseen
        seen_ = {i: m for p in folder.rglob("*.jsonl") for i, m in run._transcript_messages(p).items()}
        usd = sum(c if c is not None else run._message_usd({**m, "model": "claude-fable-5-1"}) for m in seen_.values() for c in [run._message_usd(m)])
    return usd or 0.0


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
    if not asked_for(task["brief"]):
        final = run.final_answer(task["dir"] / "repo", work, "")
        if not (final["files"] or final["removed"] or final["omitted"]):
            out.append("No file was changed.")
    return out + tests(task, work)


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
    A message counts once, where it stands first, since a resumed session's file can repeat the one before it."""
    out, once = [], set()
    files = sorted(folder.rglob("*.jsonl"), key=lambda p: ("subagents" in p.parts, p.stat().st_mtime, p.name)) if folder.is_dir() else []
    for path in files:
        agent = "subagents" in path.parts
        try:
            meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8")) if agent else {}
        except (OSError, ValueError):
            meta = {}
        messages, efforts, brief, reply, times, error = {}, {}, None, "", [], None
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
                    messages[message["id"]], efforts[message["id"]] = message, entry.get("effort")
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
                    "ended_on_error": error})
    return out


def not_a_result(row: dict, who: list, arm: dict) -> str:
    """Why this session makes the run no result, or None: what run.py sets aside, and what only the transcripts show."""
    reason = run.set_aside(row)
    if reason:
        return reason
    main = [w for w in who if w["who"] == "main" and w["requests"]]
    for w in who:
        if w["who"] == "agent" and w["ended_on_error"] and re.match(rf"\s*(?:{run._LIMIT_MESSAGE}|{run._NETWORK_MESSAGE}|{run._ACCOUNT_MESSAGE})", w["ended_on_error"]):
            return "agent_limit"
    if any(set(w["efforts"]) - {arm["effort"] or "medium"} for w in main):
        return "wrong_effort"
    if any(set(w["models"]) - set(arm.get("mains") or [arm["model"]]) for w in main):
        return "wrong_model"
    return None


def grade(task: dict, work: Path, answer: Path, scratch: Path):
    """The task's check on the work without the command's own file, which some checks would take for a change."""
    copy = Path(tempfile.mkdtemp(prefix="mrbench-work-", dir=run.runs_folder())) / "work"
    try:
        shutil.copytree(work, copy, symlinks=True, ignore=lambda d, names: [*run._uncopyable(d, names), *([".claude"] if Path(d) == work and ".claude" in names else [])])
        for _ in range(3):  # a check that a signal ended says nothing about the work, unless it ends so each time
            got = run.grade(task["dir"] / "check.py", copy, answer, 900)  # three times run.py's own limit: a busy machine mustn't fail a right answer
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


def one(step: str, name: str, arm_name: str, n: int, opts: dict, hold: money.Hold, order: list = None, most: float = None) -> dict:
    """The row of one arm's work on one task, on record with its money whatever happened to it."""
    spec, task, most = conf.tasks()[name], {t["id"]: t for t in run.load_tasks()}[name], most or conf.STOP_USD
    arm = {"id": arm_name, **conf.ARMS[arm_name]}
    row = {"id": uuid.uuid4().hex, "step": step, "task": name, "arm": arm_name, "run": n, "order": order,
           "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "claude_version": conf.VERSION,
           "plugin_commit": opts["hashes"]["commit"], "plugin_hash": opts["hashes"]["plugin_hash"], "rules_hash": opts["hashes"]["rules_hash"], "code_hash": opts["hashes"]["code_hash"],
           "options": arm.get("options"), "task_revision": task["revision"], "class": task["class"], "minutes": spec["minutes"], "most_usd": round(most, 2), "turns": [], "aside": None}
    scratch = Path(tempfile.mkdtemp(dir=run.runs_folder()))
    hold.set(id=row["id"], scratch=str(scratch), arm=arm_name, n=n)
    work, answer, wrong, reply, resume, paid, sent = scratch / "work", scratch / "answer.txt", None, "", None, 0.0, 0
    began = time.monotonic()
    try:
        shutil.copytree(task["dir"] / "repo", work)
        for how in ["first"] + ["same"] * SAME + ["new"] * NEW:
            prompt = {"first": task["brief"], "same": AGAIN.format(wrong=wrong), "new": HANDED.format(brief=task["brief"], wrong=wrong)}[how]
            if how == "same" and not resume:
                continue
            cmd, env, config = command(prompt, arm, opts, scratch, resume if how == "same" else None)
            if not run.plugin_intact(config, opts):
                row["aside"] = "plugin_changed"
                break
            out, err, code, why, seconds = session(cmd, work, env, spec["minutes"], hold, most)
            init, result, started, calls = run.read_stream(out)
            folder, resume = run.session_dir(env), init.get("session_id") or resume
            now, who = spent(folder), people(folder)
            reply = "\n\n".join(result.get("replies") or [])
            answer.write_text(reply, encoding="utf-8")
            told_usd = result.get("total_cost_usd")  # a resumed session's holds what came before, so both readings are looked at
            seen_usd = [now - paid, now - sum(t["usd"] for t in row["turns"] if t["session"] != resume)]
            gap = min((abs(told_usd - s) for s in seen_usd), default=None) if isinstance(told_usd, (int, float)) and not why else None
            facts = {"started_at": row["started_at"], "wall_ms": seconds * 1000, "exit_code": code, "stderr": err, "stopped_by": {"time": "timeout"}.get(why, why), "init": init,
                     "grade": {"verdict": "fail"}, "final_answer": None, "router": run.router_kept(env) if arm["plugin"] else None, "agent_types": run.agent_types(env), "kept": None,
                     "agents_started": started, "agent_calls": calls, "api_retries": run.api_retries(out), "transcript_cost": now - paid}
            told_row = run.record(task, config, {**opts, "budget": 0}, result, facts)
            row["turns"].append({"how": how, "session": resume, "usd": round(now - paid, 6), "usd_told": told_usd, "usd_gap": gap and round(gap, 6), "seconds": seconds, "ended_by": why, "exit": code,
                                 "subtype": result.get("subtype"), "wrong": None, "api_retries": facts["api_retries"], "denied": told_row["permission_denials"], "reply": reply[-3000:]})
            paid = now
            row["aside"] = {"stop": "stopped", "ceiling": "ceiling"}.get(why) or not_a_result(told_row, who, arm)
            if row["aside"] or why == "dear":
                break
            wrong = "\n\n".join(seen(task, work, result, reply, why, spec["minutes"]))
            row["turns"][-1]["wrong"] = wrong or None
            if not wrong:
                break
            if told or listen.orphan():
                row["aside"] = "stopped"
                break
        last = row["turns"][-1] if row["turns"] else {}
        row["visible_ok"] = bool(last) and last["wrong"] is None and last["ended_by"] is None
        row["mended_by"] = last.get("how") if row["visible_ok"] and len(row["turns"]) > 1 else None
        row["final"], row["grade"], row["solved"] = run.final_answer(task["dir"] / "repo", work, reply), None, False
        if not row["aside"]:  # a run that is no result needs no grade
            graded = grade(task, work, answer, scratch)
            row["grade"], row["solved"] = graded._asdict(), row["visible_ok"] and graded.passed
            row["aside"] = "broken_check" if graded.verdict == "broken" else None
    except BaseException as exc:
        row["aside"], row["error"] = row["aside"] or "crashed", repr(exc)[:500]
        raise
    finally:
        folder = scratch / "config/projects/run"
        who = people(folder)
        row.update(who=who, agents=sum(w["who"] == "agent" for w in who), usd=round(spent(folder) + unseen(row["turns"]), 6), unseen=round(unseen(row["turns"]), 6), seconds=round(time.monotonic() - began))
        if row["agents"] and any(w["who"] == "agent" and not (w["type"] and w["models"] and w["efforts"] and w["seconds"] is not None) and not w["ended_on_error"] for w in who):
            row["thin"] = True  # an agent whose record lacks something
        # A session that was ended by force can have paid for a reply that is on no transcript.
        hold.pay(row["id"], row["usd"] + (conf.MARGIN if any(t["ended_by"] for t in row["turns"]) or row.get("error") else 0), task=name, arm=arm_name, run=n, aside=row["aside"])
        with money.locked():
            money.add(conf.OUT / ("aside" if row["aside"] else "rows") / f"{step}.jsonl", run.rowfile.redact(row))
        if folder.is_dir():
            run.keep_copy(folder, conf.OUT / "transcripts" / row["id"])
        hold.set(id=None, scratch=None, run=0)
        shutil.rmtree(scratch, ignore_errors=True)
    return row
