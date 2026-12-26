"""One session: a prompt of a base, or a late prompt on a copy of it. It uses bench/run.py from the frozen tree for the start of a session, its sandbox and its grade."""
import collections, datetime, json, os, re, signal, subprocess, sys, time, uuid
from pathlib import Path

import bases, conf, money

sys.path.insert(0, str(conf.TREE / "bench"))
import run  # noqa: E402

run.RUNS = conf.RUNS
# Why a run is no result. The first kind passes, so it is tried again after a pause. Three of the second kind stop the step for a look.
PASSES = ("limit", "network", "agent_limit")
STOPS = (*run.NO_RETRY, "wrong_effort", "wrong_model", "broken_check", "base_cut", "not_the_base")

told = []  # a signal, or the end of the process that started this one


def listen() -> None:
    parent = os.getppid()
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda n, frame: told.append(signal.Signals(n).name))
    listen.orphan = lambda: os.getppid() != parent
listen.orphan = lambda: False


def options() -> dict:
    """What every session of this process gets."""
    frozen, hidden = json.loads((conf.OUT / "FROZEN.json").read_text()), run.answer_paths(str(conf.OUT), *conf.ANSWERS)
    if conf.API:  # this proof runs inside a folder that every paid run has hidden, and a rule against it would close the work folder too
        hidden = [h for h in hidden if Path(h).resolve() not in conf.RUNS.resolve().parents]
    return {"claude": conf.CLAUDE, "model": conf.SONNET, "budget": 1, "claude_version": conf.VERSION, "commit": frozen["commit"], "dirty": False, "managed": run.managed_settings(),
            "hidden": hidden, "hashes": frozen}


def base_env() -> dict:
    """The small environment of a session, written out: conf.py has thrown away everything else."""
    env = {k: os.environ[k] for k in conf.SMALL if k in os.environ}
    if conf.FAKE:
        env.update({k: v for k, v in os.environ.items() if k.startswith("FAKE")})
    if conf.API:
        env.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
        env.update(ANTHROPIC_API_KEY="none", ANTHROPIC_BASE_URL=conf.API)
    return env


def command(prompt: str, model: str, opts: dict, scratch: Path, resume: str = None, fork: bool = False) -> tuple:
    config = {"id": model, "plugin": False, "model": conf.MODELS[model]}
    cmd, env = run.command(prompt, config, {**opts, "config_dir": str(scratch / "config"), "scratch": str(scratch)}, base_env())
    at = cmd.index("--max-budget-usd")  # a session is told its budget, and a person's has none: session() minds the money instead
    del cmd[at:at + 2]
    at = cmd.index("--setting-sources")
    env["CLAUDE_CODE_PROMPT_CACHE_TTL"] = "1h"  # as a subscription's conversation has it, so a base's cache lasts from one copy to the next
    if conf.API:
        env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    return cmd[:at] + (["--resume", resume] if resume else []) + (["--fork-session"] if fork else []) + cmd[at:], env, config


# ---- what the transcripts say

def entries(path: Path) -> list:
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n") if path.is_file() else []:  # not splitlines(): a reply can hold U+2028
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def known(folder: Path) -> set:
    """The entries and the messages a conversation held before: a copy's transcript repeats them all, and they were paid for once."""
    return {x for p in folder.rglob("*.jsonl") for e in entries(p) for x in (e.get("uuid"), _message(e).get("id")) if x} if folder.is_dir() else set()


def before(base: str) -> set:
    return known(bases.saved(base) / "config/projects/run")


def _message(e: dict) -> dict:
    return e["message"] if isinstance(e.get("message"), dict) else {}


def _text(content) -> str:
    return content if isinstance(content, str) else "\n".join(b.get("text") or "" for b in content if isinstance(b, dict) and b.get("type") == "text") if isinstance(content, list) else ""


def _usd(m: dict) -> float:
    c = run._message_usd(m)
    return c if c is not None else run._message_usd({**m, "model": "claude-fable-5-1"}) or 0.0  # a model with no price counts as the dearest, so nothing runs on unseen


def prompt_size(m: dict) -> int:
    u = m["usage"]
    return sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def people(folder: Path, old: set) -> list:
    """One record for each conversation and each agent with something new in it, from the transcripts alone. A message counts once, and none that is in `old`."""
    out, once = [], set(old)
    files = sorted(folder.rglob("*.jsonl"), key=lambda p: ("subagents" in p.parts, p.stat().st_mtime, p.name)) if folder.is_dir() else []
    for path in files:
        messages, efforts, times, error, compacted = {}, {}, [], None, False
        for e in entries(path):
            if e.get("uuid") in old:
                continue
            m = _message(e)
            compacted = compacted or e.get("type") == "system" and e.get("subtype") == "compact_boundary"
            if e.get("timestamp"):
                times.append(e["timestamp"])
            if e.get("type") == "assistant":
                error = _text(m.get("content"))[:300] if e.get("isApiErrorMessage") else None
                if m.get("id") and isinstance(m.get("usage"), dict) and m.get("model") != "<synthetic>" and m["id"] not in once:
                    messages[m["id"]], efforts[m["id"]] = m, e.get("effort")
        if not messages and not error and not compacted:
            continue
        once |= set(messages)
        models, tokens, each = collections.Counter(), collections.Counter(), list(messages.values())
        for m in each:
            u, hour = m["usage"], (m["usage"].get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
            models[m["model"]] += _usd(m)
            tokens.update({"input": u.get("input_tokens") or 0, "cache_read": u.get("cache_read_input_tokens") or 0, "output": u.get("output_tokens") or 0,
                           "cache_write_5m": (u.get("cache_creation_input_tokens") or 0) - hour, "cache_write_1h": hour})
        out.append({"who": "agent" if "subagents" in path.parts else "main", "id": path.stem.replace("agent-", ""), "models": {k: round(v, 6) for k, v in models.items()},
                    "efforts": dict(collections.Counter(str(v) for v in efforts.values())), "requests": len(each), "tokens": dict(tokens), "usd": round(sum(models.values()), 6),
                    "at_start": prompt_size(each[0]) if each else None, "cached_at_start": each[0]["usage"].get("cache_read_input_tokens") or 0 if each else None,
                    "at_end": prompt_size(each[-1]) + (each[-1]["usage"].get("output_tokens") or 0) if each else None,
                    "began": min(times, default=None), "ended": max(times, default=None), "compacted": compacted, "ended_on_error": error})
    return out


def spent(folder: Path, old: set) -> float:
    return sum(w["usd"] for w in people(folder, old))


def own_total(told_usd, told_before: float, seen: float):
    """What Claude Code counts for this prompt alone. A resumed session's total holds what came before; should it not, the other reading fits better."""
    return round(min((told_usd - told_before, told_usd), key=lambda x: abs(x - seen)), 9) if isinstance(told_usd, (int, float)) else told_usd


# ---- one start of claude

def session(cmd: list, work: Path, env: dict, minutes: float, hold: money.Hold, old: set) -> tuple:
    """Ended by itself, by its time ("time"), by what the run may cost at all ("dear"), by the ceiling ("ceiling") or by a signal ("stop")."""
    proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    hold.set(session=proc.pid, session_born=money.born(proc.pid))
    begin, why, folder = time.monotonic(), None, run.session_dir(env)
    while True:
        try:
            out, err = proc.communicate(timeout=conf.POLL)
            break
        except subprocess.TimeoutExpired:
            usd = spent(folder, old)
            why = ("stop" if told or listen.orphan() else "dear" if usd >= conf.STOP_USD - conf.MARGIN else "ceiling" if not hold.enough(usd)
                   else "time" if time.monotonic() - begin > 60 * minutes else None)
            if why:
                run.end_session(proc)
                out, err = proc.communicate()
                break
    run.end_session(proc)  # a job it left in the background
    hold.set(session=None)
    return out, err, None if why else proc.returncode, why, round(time.monotonic() - begin)


def not_a_result(told_row: dict, who: list, model: str) -> str:
    """The technical failures, or None: what run.py sets aside, and what only the transcripts show."""
    reason = run.set_aside(told_row)
    if reason:
        return reason
    if told_row["is_error"] and re.match(r"\s*API Error: 4\d\d\b(?!.*too long)", told_row["answer"] or ""):
        return "api_rejected"  # part-way too: what the API refuses is no answer of the model. A reply or a conversation that grew too long is a miss
    for w in who:
        if w["who"] == "agent" and w["ended_on_error"] and re.match(rf"\s*(?:{run._LIMIT_MESSAGE}|{run._NETWORK_MESSAGE}|{run._ACCOUNT_MESSAGE})", w["ended_on_error"]):
            return "agent_limit"
    main = [w for w in who if w["who"] == "main" and w["requests"]]
    if any(set(w["efforts"]) - {"medium"} for w in main):
        return "wrong_effort"
    if any(set(w["models"]) - {conf.MODELS[model]} for w in main):
        return "wrong_model"
    return None


def grade(task: dict, work: Path, answer: Path):
    """The task's check on its folder alone, as fresh runs were graded."""
    for _ in range(3):  # a check that a signal ended says nothing about the work, unless it ends so each time
        got = run.grade(task["dir"] / "check.py", work, answer, 900)  # three times run.py's own limit: a busy machine mustn't fail a right answer
        if not re.fullmatch(r"the check exited -\d+", got.reason or ""):
            break
    return got


def one(step: str, base: str, name: str, who: str, n: int, opts: dict, hold: money.Hold) -> dict:
    """One prompt, on record with its money whatever happened to it. `who` is "base" for a prompt that makes a base, else the model of a late prompt.
    The row, or the saved base, is written before the money: a kill between the two leaves both to settle(), and nothing is run again."""
    making, model, folder = who == "base", "sonnet" if who == "base" else who, conf.task(name)["folder"]
    task, had = {t["id"]: t for t in run.load_tasks()}[name], bases.state(base)
    row = {"id": uuid.uuid4().hex, "step": step, "task": name, "base": base, "model": who, "run": n, "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "claude_version": conf.VERSION, "commit": opts["hashes"]["commit"], "rules_hash": opts["hashes"]["rules_hash"], "code_hash": opts["hashes"]["code_hash"], "tree_hash": opts["hashes"]["tree_hash"],
           "base_hash": had["hash"], "task_revision": task["revision"], "aside": None, "solved": False, "grade": None, "usd": 0.0}
    scratch, began, old, done, last = conf.place(base), time.monotonic(), before(base), None, had["prompts"][-1] if had["prompts"] else {}
    log = scratch / "config/projects/run"
    try:
        bases.lay(base)
        hold.set(id=row["id"], scratch=str(scratch), base=base, model=who, n=n)
        cmd, env, config = command(conf.FRAME.format(folder=folder, brief=task["brief"]), model, opts, scratch, last.get("session"), not making)
        out, err, code, why, seconds = session(cmd, scratch / "work", env, conf.BASE_MINUTES if making else conf.MINUTES, hold, old)
        init, result, started, calls = run.read_stream(out)
        people_, reply = people(log, old), "\n\n".join(result.get("replies") or [])
        mains = [w for w in people_ if w["who"] == "main" and w["requests"]]
        seen = sum(w["usd"] for w in people_)
        own = own_total(result.get("total_cost_usd"), last.get("told", 0.0), seen)
        extra = max(0.0, own - seen) if isinstance(own, (int, float)) and not why else 0.0  # what no transcript shows
        by_model = collections.Counter()
        for w in people_:
            by_model.update(w["models"])
        facts = {"started_at": row["started_at"], "wall_ms": seconds * 1000, "exit_code": code, "stderr": err, "stopped_by": {"time": "timeout"}.get(why, why), "init": init,
                 "grade": {"verdict": "fail"}, "final_answer": None, "router": None, "agent_types": run.agent_types(env), "kept": None, "agents_started": started, "agent_calls": calls,
                 "api_retries": run.api_retries(out), "transcript_cost": seen}
        # run.py tells a request that the API refused by its price of 0, which a resumed session's total hides
        told_row = run.record(task, config, {**opts, "budget": 0}, {**result, "total_cost_usd": own} if result else result, facts)
        row.update(session=init.get("session_id"), usd=round(seen + extra, 6), unseen=round(extra, 6), usd_told=result.get("total_cost_usd"), by_model={k: round(v, 6) for k, v in by_model.items()},
                   seconds=seconds, ended_by=why, exit=code, subtype=result.get("subtype"), who=people_, agents=sum(w["who"] == "agent" for w in people_), reply=reply[-3000:],
                   tokens_at_start=mains[0]["at_start"] if mains else None, cached_at_start=mains[0]["cached_at_start"] if mains else None, tokens_at_end=mains[-1]["at_end"] if mains else None,
                   base_tokens=last.get("size"), compacted=any(w["compacted"] for w in people_), denied=told_row["permission_denials"], api_retries=facts["api_retries"])
        row["aside"] = {"stop": "stopped", "ceiling": "ceiling"}.get(why) or not_a_result(told_row, people_, model)
        ended = not why and not result.get("is_error") and bool(reply.strip())
        if not row["aside"] and making and (not ended or not mains or row["compacted"]):
            row["aside"] = "base_cut"  # no whole conversation to go on from
        if not row["aside"] and not making and not row["compacted"] and mains and mains[0]["at_start"] < .5 * last["size"]:  # half: a model may not be sent another one's thoughts
            row["aside"] = "not_the_base"  # the copy didn't carry its base: a fault of the test, and no answer to its question
        if not row["aside"] and making:
            done = {"task": name, "id": row["id"], "session": row["session"], "usd": row["usd"], "told": result.get("total_cost_usd") or 0.0, "seconds": seconds, "size": row["tokens_at_end"]}
        elif not row["aside"]:
            work = scratch / "work" / folder
            answer = scratch / "answer.txt"
            answer.write_text(reply, encoding="utf-8")
            row.update(final=run.final_answer(task["dir"] / "repo", work, reply), outside=bases.outside(base, folder)[:40])
            graded = grade(task, work, answer)
            row.update(grade=graded._asdict(), solved=bool(ended and graded.passed), ended_well=ended, aside="broken_check" if graded.verdict == "broken" else None)
    except BaseException as exc:
        row.update(aside=row["aside"] or "crashed", error=repr(exc)[:500], usd=max(row["usd"], spent(log, old)))
        done = None
        raise
    finally:
        # A session that was ended by force can have paid for a reply that is on no transcript.
        paid = row["usd"] + (conf.MARGIN if row.get("ended_by") or row.get("error") else 0)
        row["paid"] = round(paid, 6)
        if log.is_dir():
            run.keep_copy(log, conf.OUT / "transcripts" / row["id"])
        if done:
            bases.save(base, {**done, "paid": row["paid"]})
        with money.locked():
            money.add(conf.OUT / ("aside" if row["aside"] else "rows") / f"{'bases' if making and not row['aside'] else step}.jsonl", run.rowfile.redact(row))
        if conf.FAKE and os.environ.get("REAL_CUT") == "money":  # a proof kills the process here, between the row and its money
            os.kill(os.getpid(), signal.SIGKILL)
        hold.pay(row["id"], paid, task=name, base=base, run=n, aside=row["aside"])
        hold.set(id=None, scratch=None, run=0)
        bases.clear(base)
    return row
