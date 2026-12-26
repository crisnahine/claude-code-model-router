#!/usr/bin/env python3
"""Stands in for claude in the proofs: calls nothing, costs nothing. It answers with the task's own solution, in the task's folder of the project, and leaves transcripts
as Claude Code does: a fork repeats its base's entries under a new session. FAKE is JSON: {"TASK|WHO": [what each start does in turn, the last for all later ones]}, WHO
being base, sonnet or opus, with * for any: ok, wrong (a stored wrong answer), root (writes in the project's root), none (changes nothing), stray (solves, and changes another
folder), mute (solves and says nothing), limit, network, account, rejected (a request the API refuses, for nothing), refused (one it refuses part-way), toolong (a reply past the output limit), agentlimit, cut (ends without a result line), hang, dear (goes on spending), loweffort, othermodel, lost
(the copy doesn't carry its base), compact (the conversation is compacted), small (a base prompt that adds little), big (one that adds much).
It writes what it finds wrong in its own settings to FAKE_STATE/leaks, and what each start found to FAKE_STATE/found."""
import json, os, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True  # else the system's Python keeps a compiled copy of each check outside the proofs' folder
a = sys.argv
if "--version" in a:
    print("2.1.358 (stand-in)")
    sys.exit(0)
given = dict(os.environ)  # before conf.py makes it small
state, tree = Path(os.environ["FAKE_STATE"]), Path(os.environ["FAKE_TREE"])
flag = lambda f, d=None: a[a.index(f) + 1] if f in a else d  # noqa: E731
prompt, resume, fork, model = a[a.index("-p") + 1], flag("--resume"), "--fork-session" in a, flag("--model")
config, here = Path(os.environ["CLAUDE_CONFIG_DIR"]), Path.cwd()
project, base = config / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"], here.parent.name
sys.path[:0] = [str(tree / "bench"), str(Path(__file__).resolve().parent)]
os.environ.update(REAL_OUT=str(tree.parent), REAL_CLAUDE="x")
import answers, bases, conf  # noqa: E401,E402
import run  # noqa: E402

briefs = {f.parent.name: json.loads(f.read_text())["brief"] for f in (tree / "bench/tasks").glob("*/task.json") if f.parent.name in {**conf.LATE, **conf.FIRST}}
name = next(t for t in briefs if prompt == conf.FRAME.format(folder=conf.task(t)["folder"], brief=briefs[t]))
who = {"claude-opus-5-6": "opus", "claude-sonnet-5-6": "sonnet"}[model] if fork else "base"
plan, count = json.loads(given.get("FAKE") or "{}"), state / f"{name}~{base}~{who}"
turn = len(count.read_text()) if count.exists() else 0
with open(count, "a") as f:
    f.write("x")
does = next((plan[k] for k in (f"{name}|{who}", f"{name}|{base}|{who}", f"{name}|*", f"*|{who}", "*|*") if k in plan), ["ok"])
do = does[min(turn, len(does) - 1)]

old = [json.loads(x) for x in (project / f"{resume}.jsonl").read_text().split("\n") if x] if resume else []
with open(state / "found", "a") as f:
    f.write(json.dumps({"task": name, "base": base, "who": who, "files": bases.digest(here), "conversation": resume, "held": sum(e["type"] == "assistant" for e in old),
                        "beside": sorted(p.name for p in here.parent.parent.iterdir()), "sessions": sorted(p.name for p in project.glob("*.jsonl")) if project.is_dir() else []}) + "\n")

# what a run must not be able to see
settings = json.loads(flag("--settings"))
fs, rules = settings["sandbox"]["filesystem"], settings["permissions"]["deny"]
under = lambda p, tops: any(Path(h) == Path(p) or Path(h) in Path(p).parents for h in tops)  # noqa: E731
other = here.parent.parent / ("late-b" if base == "late-a" else "late-a")
leaks = [f"{p} is open to {w}" for p in (str(tree.resolve()), str(tree.resolve().parent / "bases"), str(conf.REPO), conf.HARD, "/private/tmp/claude",
         *(str(Path.home() / p) for p in (".claude/projects", ".claude/file-history", ".config/superpowers", "Documents/Projects", ".cache")))
         for w, ok in (("Bash", under(p, fs["denyRead"])), ("Read", any(p.startswith(r[6:-4]) for r in rules if r.startswith("Read(//")))) if not ok]
leaks += [f"{p} is open to Bash" for p in (str(other), str(Path(__file__).resolve().parent)) if not under(p, fs["denyRead"])]
leaks += [f"{p} is opened again" for p in fs["allowRead"] if Path(p).resolve() != here.parent.resolve()]
leaks += [f"{k} in the environment" for k in given if k not in conf.SMALL and not k.startswith(("FAKE", "CLAUDE_CODE_", "CLAUDE_CONFIG_DIR", "ZDOTDIR", "__CF", "PWD", "SHLVL", "OLDPWD", "_", "LC_"))]
leaks += [f"{f} in the command" for f in ("--max-budget-usd", "--plugin-dir", "--effort") if f in a] + ([] if "--model" in a else ["no model is named"])
leaks += [f"{p.relative_to(here)} lies in the project" for p in here.rglob("*") if p.name in ("task.json", "check.py", "probe.py", "generate.py", "expected.json", "expected.py", "facts.py", "solution", "wrong", "right")]
if leaks:
    with open(state / "leaks", "a") as f:
        f.write("\n".join(leaks) + "\n")

sid = str(uuid.uuid4()) if fork or not resume else resume
main = project / f"{sid}.jsonl"
main.parent.mkdir(parents=True, exist_ok=True)
if fork and do != "lost":  # as Claude Code does it: the same entries and messages, under the new session
    main.write_text("".join(json.dumps({**e, "sessionId": sid}) + "\n" for e in old))
now = lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")  # noqa: E731
def say(**k): print(json.dumps(k), flush=True)
def put(path, **k):
    with open(path, "a") as f:
        f.write(json.dumps({"timestamp": now(), "sessionId": sid, "uuid": str(uuid.uuid4()), **k}) + "\n")
def spend(path, usd, model_, text, size=0, **k):  # one reply that costs `usd` and holds `size` tokens before it
    price = json.loads((tree / "bench/prices.json").read_text())[model_]
    put(path, type="assistant", effort=level, message={"id": f"msg_{uuid.uuid4().hex[:12]}", "role": "assistant", "model": model_, "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": 0, "output_tokens": max(0, round((usd - size * price["cache_read"] / 1e6) / price["output"] * 1e6)), "cache_read_input_tokens": size, "cache_creation_input_tokens": 0}}, **k)
def total():  # as Claude Code counts it: a resumed session's total holds what came before, and here a tenth of a cent for each prompt that no transcript shows
    seen = {i: m for p in (main, *project.glob(f"{sid}/subagents/*.jsonl")) for i, m in run._transcript_messages(p).items()}
    return sum(run._message_usd(m) or 0 for m in seen.values()) + .001 * main.read_text().count('"role": "user"')


held = ([22_000] + [e["message"]["usage"]["cache_read_input_tokens"] + e["message"]["usage"]["output_tokens"] for e in old if e["type"] == "assistant"])[-1]
level, model = {"loweffort": "low"}.get(do, "medium"), "claude-haiku-5-5" if do == "othermodel" else model
say(type="system", subtype="init", session_id=sid, plugins=[], plugin_errors=[], apiKeySource="none")
put(main, type="user", message={"role": "user", "content": prompt})
if do in ("limit", "account", "network"):
    spend(main, .05, model, "working", held)
    text, status = {"limit": ("You've hit your session limit · resets 7pm", 429), "account": ("Credit balance is too low", 402), "network": ("API Error: Unable to connect to API (ECONNRESET)", None)}[do]
    say(type="result", subtype="success", is_error=True, result=text, api_error_status=status, total_cost_usd=total(), num_turns=1, duration_ms=1)
    sys.exit(1)

if do in ("rejected", "refused"):
    if do == "refused":
        spend(main, .05, model, "working", held + 500)
    seen = .05 * (do == "refused") + sum(run._message_usd(e["message"]) for e in old if e["type"] == "assistant") + .001 * sum(e["type"] == "user" for e in old)
    say(type="result", subtype="success", is_error=True, result="API Error: 400 messages.1.content.0: Invalid signature in thinking block", api_error_status=400, total_cost_usd=seen, num_turns=1, duration_ms=1)
    sys.exit(1)

if do == "toolong":
    spend(main, .05, model, "working", held + 500)
    answers.give(name, here / conf.task(name)["folder"])
    say(type="result", subtype="success", is_error=True, result="API Error: Claude's response exceeded the 32000 output token maximum.", api_error_status=None, total_cost_usd=total(), num_turns=2, duration_ms=1)
    sys.exit(1)

usd = json.loads(given.get("FAKE_USD") or "{}").get(who, .1)
time.sleep(float(given.get("FAKE_SLEEP") or 0))
if do in ("dear", "hang"):
    spend(main, usd, model, "at it", held + 500)
    while True:
        spend(main, usd if do == "dear" else 0, model, "still at it")
        time.sleep(.2)
if do == "agentlimit":
    folder = project / sid / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "agent-1.meta.json").write_text(json.dumps({"agentType": "general-purpose", "description": "x"}))
    put(folder / "agent-1.jsonl", type="user", message={"role": "user", "content": "x"})
    spend(folder / "agent-1.jsonl", .02, model, "found it")
    put(folder / "agent-1.jsonl", type="assistant", isApiErrorMessage=True, message={"id": "e", "model": "<synthetic>", "content": [{"type": "text", "text": "You've hit your session limit · resets 7pm"}], "usage": {}})
if do == "compact":
    put(main, type="system", subtype="compact_boundary", content="Conversation compacted")
    held = 20_000
spend(main, usd / 2, model, "reading", 1_000 if do == "lost" else held + 500)
if who == "base":  # its last reply leaves the conversation this much longer, itself counted
    price, end = json.loads((tree / "bench/prices.json").read_text())[model], held + {"small": 5_000, "big": 90_000}.get(do, 45_000)
    spend(main, usd / 2, model, "done", round((end - usd / 2 * 1e6 / price["output"]) / (1 - price["cache_read"] / price["output"])))
else:
    spend(main, usd / 2, model, "done", held + 3_000)

folder = here / conf.task(name)["folder"]
if do in ("root", "wrong"):
    answers.give(name, here if do == "root" else folder, *([] if do == "root" else ["wrong", answers.kinds(name, "wrong")[0]]))
elif do != "none" and name not in conf.HALVED:
    answers.give(name, folder)
if do == "stray":
    next(p for p in sorted((here / conf.LATE["licence-inventory"]["folder"]).iterdir()) if p.is_file()).write_text("changed")
if do == "cut":
    sys.exit(1)
say(type="result", subtype="success", is_error=False, result="" if do == "mute" else "Here it is.\n\nDONE", session_id=sid, total_cost_usd=total(), num_turns=3, duration_ms=5)
