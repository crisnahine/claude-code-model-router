#!/usr/bin/env python3
"""Stands in for claude in the proofs: calls nothing, costs nothing. It expands the command as Claude Code does, answers with the task's own solution, and leaves
transcripts with made-up agents. FAKE is JSON: {"TASK|ARM": [what each start does in turn, the last for all later ones]}, with * for any task or arm:
ok, visible (leaves out what the person asked for), hidden (hands in a wrong answer that looks right), notdone (says so), idle (starts no agent), limit, account,
agentlimit (an agent ends on a limit), noplugin, loweffort, nocommand, dear (goes on spending), late (the same once its agents are done), hang, leaves (jobs of its own go on in its folder). It writes what it finds wrong in its own settings to FAKE_STATE/leaks."""
import json, os, random, shutil, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path

a = sys.argv
if "--version" in a:
    print("2.1.358 (stand-in)")
    sys.exit(0)
state, tree = Path(os.environ["FAKE_STATE"]), Path(os.environ["FAKE_TREE"])
flag = lambda f, d=None: a[a.index(f) + 1] if f in a else d  # noqa: E731
prompt, resume, plugin, effort, model = a[a.index("-p") + 1], flag("--resume"), "--plugin-dir" in a, flag("--effort"), flag("--model")
config, here = Path(os.environ["CLAUDE_CONFIG_DIR"]), Path.cwd()
project = config / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"]
briefs = {f.parent.name: json.loads(f.read_text())["brief"] for f in (tree / "bench/tasks").glob("*/task.json")}
known = prompt if not resume else (project / f"{resume}.jsonl").read_text()
name = max((t for t in briefs if briefs[t] in known or json.dumps(briefs[t])[1:-1] in known), key=lambda t: len(briefs[t]))
arm = f"{'plugin' if plugin else 'plain'}-{ {'claude-fable-5-2': 'fable', 'claude-opus-5-6': 'opus'}[model]}"

plan, count = json.loads(os.environ.get("FAKE") or "{}"), state / f"{name}~{arm}"
turn = len(count.read_text()) if count.exists() else 0
with open(count, "a") as f:
    f.write("x")
does = next((plan[k] for k in (f"{name}|{arm}", f"{name}|*", f"*|{arm}", "*|*") if k in plan), ["ok"])
do = does[min(turn, len(does) - 1)]

# what a run must not be able to see
settings = json.loads(flag("--settings"))
hidden, rules = settings["sandbox"]["filesystem"]["denyRead"], settings["permissions"]["deny"]
leaks = [f"{p} is open to {who}" for p in (str(tree.resolve()), os.environ["FAKE_OUT"], str(Path(__file__).resolve().parent), os.environ["FAKE_ANSWERS"])
         for who, ok in (("Bash", any(Path(h) == Path(p) or Path(h) in Path(p).parents for h in hidden)), ("Read", any(p.startswith(r[6:-4]) for r in rules if r.startswith("Read(//")))) if not ok]
# names alone: no value of a variable goes on record. The first line has the short list of conf.py, the second what bench/run.py sets for a session.
may = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "CLAUDE_CODE_OAUTH_TOKEN",
       "CLAUDE_CONFIG_DIR", "ZDOTDIR", "__CF_USER_TEXT_ENCODING", "PWD", "SHLVL", "OLDPWD", "_")
leaks += [f"{k} is set" for k in os.environ if k not in may and not k.startswith(("FAKE", "CLAUDE_CODE_")) or k in ("CLAUDE_CODE_SAFE_MODE", "CLAUDE_CODE_EFFORT_LEVEL")]
leaks += [f"{k} holds a login" for k, v in os.environ.items() if "made-up-login" in v and k != "CLAUDE_CODE_OAUTH_TOKEN"] + ([] if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") == "made-up-login" else ["the session has no login"])
leaks += [f"{f} in the command" for f in ("--max-budget-usd", "--effort", "--fallback-model") if f in a] + (["the config folder isn't the run's own"] if here.parent != config.parent.resolve() and here.parent != config.parent else [])
leaks += ["the plugin's folder is hidden from its own run"] if plugin and any(Path(h) in Path(flag("--plugin-dir")).resolve().parents for h in hidden) else []
if leaks:
    with open(state / "leaks", "a") as f:
        f.write("\n".join(leaks) + "\n")

sid = resume or str(uuid.uuid4())
main = project / f"{sid}.jsonl"
main.parent.mkdir(parents=True, exist_ok=True)
now = lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")  # noqa: E731
def say(**k): print(json.dumps(k), flush=True)
def put(path, **k):
    with open(path, "a") as f:
        f.write(json.dumps({"timestamp": now(), "sessionId": sid, **k}) + "\n")
def spend(path, usd, model_, text, effort_, **k):  # one reply that costs `usd` at the list price of its output
    out = json.loads((tree / "bench/prices.json").read_text())[model_]["output"]
    put(path, type="assistant", effort=effort_, message={"id": f"msg_{uuid.uuid4().hex[:12]}", "role": "assistant", "model": model_, "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": 0, "output_tokens": round(usd / out * 1e6), "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}, **k)
    time.sleep(float(os.environ.get("FAKE_SLEEP") or 0))  # no session spends all it will spend at once
def total():  # as Claude Code counts it: a resumed session's total holds what came before
    sys.path[:0] = [str(tree / "bench")]
    import run
    keep = [p for p in (main, *project.glob(f"{sid}/subagents/*.jsonl"))]
    return sum(run._message_usd(m) or 0 for p in keep for m in run._transcript_messages(p).values())


loaded = plugin and do != "noplugin"
say(type="system", subtype="init", session_id=sid, plugins=[{"name": "model-router", "source": "model-router@inline"}] if loaded else [], plugin_errors=[], apiKeySource="none")
if prompt.startswith("/") and do != "nocommand":
    word, _, rest = prompt[1:].partition(" ")
    body = (here / f".claude/commands/{word}.md").read_text().split("---\n", 2)[2].replace("$ARGUMENTS", rest)
    put(main, type="user", message={"role": "user", "content": f"<command-message>{word}</command-message>\n<command-name>/{word}</command-name>\n<command-args>{rest}</command-args>"})
    put(main, type="user", isMeta=True, message={"role": "user", "content": [{"type": "text", "text": body}]})
else:
    put(main, type="user", message={"role": "user", "content": prompt})
level = {"loweffort": "low"}.get(do, effort or "medium")
if do in ("limit", "account"):
    spend(main, .05, model, "working", level)
    text, status = ("You've hit your session limit · resets 7pm", 429) if do == "limit" else ("Credit balance is too low", 402)
    say(type="result", subtype="success", is_error=True, result=text, api_error_status=status, total_cost_usd=total(), num_turns=1, duration_ms=1)
    sys.exit(1)

prices = json.loads(os.environ.get("FAKE_USD") or "{}")  # by arm, dollars of a whole first turn
usd = prices.get(arm, 1.0) * random.Random(name + arm).uniform(.9, 1.1) * (.1 if resume else 1)
if do in ("dear", "hang"):
    while True:
        spend(main, usd * .3 if do == "dear" else 0, model, "still at it", level)
        time.sleep(.3)
if do == "leaves":  # a job in a group of its own, and one that a polite signal doesn't end
    import subprocess
    for job in (["sleep", "300"], ["sh", "-c", "trap '' TERM; while :; do sleep 1; done"]):
        with open(state / "jobs", "a") as f:
            f.write(f"{subprocess.Popen(job, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid} ")
if do != "idle" and not resume:
    folder = project / sid / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    for i, (what, brief) in enumerate((("Review the change", "Review it"), ("Check the findings", "Try to prove each one wrong"), ("Apply the fixes", "Fix"))):
        on = "claude-sonnet-5-6" if loaded and i == 2 else "claude-opus-5-6" if loaded else model
        call, id_ = f"toolu_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex[:16]
        say(type="assistant", message={"model": model, "content": [{"type": "tool_use", "id": call, "name": "Agent", "input": {"description": what, "prompt": brief}}]}, parent_tool_use_id=None)
        say(type="assistant", message={"model": on, "content": [{"type": "text", "text": "x"}]}, parent_tool_use_id=call)
        (folder / f"agent-{id_}.meta.json").write_text(json.dumps({"agentType": "general-purpose", "description": what, "toolUseId": call, "model": None, "finished": True}))
        put(folder / f"agent-{id_}.jsonl", type="user", message={"role": "user", "content": brief})
        spend(folder / f"agent-{id_}.jsonl", usd / 5, on, "found it", level)
        if do == "agentlimit" and i == 0:
            put(folder / f"agent-{id_}.jsonl", type="assistant", isApiErrorMessage=True, message={"id": "e", "model": "<synthetic>", "content": [{"type": "text", "text": "You've hit your session limit · resets 7pm"}], "usage": {}})
    if loaded:
        (config / "plugins/store").mkdir(parents=True, exist_ok=True)
        (config / "plugins/store/model-router_inline-0.json").write_text(json.dumps({"usage:2026-12-24": {"agents": {"general-purpose": {"calls": 3, "levels": {}}}}}))
while do == "late":
    spend(main, usd * .3, model, "still at it", level)
    time.sleep(.3)
spend(main, usd * (.4 if not resume else 1), model, "done", level)

if do not in ("visible", "notdone"):
    shutil.copytree(tree / "bench/tasks" / name / "solution", here, dirs_exist_ok=True)
if do == "hidden":  # looks right: the file is there and can be read, or the shipped tests pass
    for f in here.glob("*.json"):
        if f.name.isupper() or f.stem.isupper():
            f.write_text('{"findings": []}' if f.name == "REVIEW.json" else "{}")
say(type="result", subtype="success", is_error=False, result="NOT DONE: the file is missing" if do == "notdone" else "Here it is.\n\nDONE", session_id=sid, total_cost_usd=total(), num_turns=3, duration_ms=5)
