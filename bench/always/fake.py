#!/usr/bin/env python3
"""Stands in for claude in the proofs: calls nothing, costs nothing. It answers with the prompt's own solution and leaves transcripts with made-up agents. On a side with a plugin
the conversation runs on Sonnet at low effort, and the total holds a request of the plugin's own that no transcript shows, only the debug file. FAKE is JSON: {"TASK|SIDE": [what each
start does in turn, the last for all later ones]}, with * for any task or side: ok, visible (changes nothing), hidden (hands in a wrong answer that looks right), notdone (says so), modest (says so of work that is right),
idle (starts no agent), limit, account, agentlimit (an agent ends on a limit), noplugin, unsorted (the plugin asks nothing of its own), loweffort (one level lower than asked),
othermodel (another model answers), dear (goes on spending), hang, tamper (changes its plugin's folder). It writes what it finds wrong in its own start to FAKE_STATE/leaks."""
import json, os, random, shutil, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path

a = sys.argv
if "--version" in a:
    print("2.1.358 (stand-in)")
    sys.exit(0)
state, tree, out_ = Path(os.environ["FAKE_STATE"]), Path(os.environ["FAKE_TREE"]), Path(os.environ["FAKE_OUT"])
flag = lambda f, d=None: a[a.index(f) + 1] if f in a else d  # noqa: E731
prompt, resume, plugin = a[a.index("-p") + 1], flag("--resume"), flag("--plugin-dir")
config, here = Path(os.environ["CLAUDE_CONFIG_DIR"]), Path.cwd()
project = config / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"]
sid = resume or str(uuid.uuid4())
main = project / f"{sid}.jsonl"
known = (main.read_text() if resume else "") + json.dumps(prompt)

# which prompt of which task this is: the last one that was typed
places = [(known.rfind(json.dumps(b)[1:-1]), len(b), f.parent.name, i, len(many), f.parent / (f"solution-{i}" if len(many) > 1 else "solution"))
          for f in (tree / "bench/tasks").glob("*/task.json") for t in [json.loads(f.read_text())] for many in [[p["brief"] for p in t.get("prompts") or [t]]] for i, b in enumerate(many, 1)]
_, _, name, nth, of, solution = max(places)

# which side this is: by what its settings file and its command say, so a start without them is no side's
file, given, sides = json.loads((config / "settings.json").read_text()), json.loads(flag("--settings")), json.loads(os.environ["FAKE_SIDES"])
model = file.get("model")
effort = ((file.get("modelSettings") or {}).get(model) or {}).get("effortLevel")
options = (given.get("pluginConfigs") or {}).get("model-router@inline", {}).get("options")
build = json.loads((Path(plugin) / ".claude-plugin/plugin.json").read_text())["version"] if plugin else None
side = next((s for s, x in sides.items() if (x["model"], x["effort"], x.get("options"), x.get("build")) == (model, effort, options, build)), "nobody")

plan, count = json.loads(os.environ.get("FAKE") or "{}"), state / f"{name}~{side}"
turn = len(count.read_text()) if count.exists() else 0
with open(count, "a") as f:
    f.write("x")
does = next((plan[k] for k in (f"{name}|{side}", f"{name}|*", f"*|{side}", "*|*") if k in plan), ["ok"])
do = does[min(turn, len(does) - 1)]

# what must not be so
hidden, rules = given["sandbox"]["filesystem"]["denyRead"], given["permissions"]["deny"]
leaks = [f"{p} is open to {who}" for p in (str(tree.resolve()), str(Path.home() / ".config/model-router-bench"))
         for who, ok in (("Bash", any(Path(h) == Path(p) or Path(h) in Path(p).parents for h in hidden)), ("Read", any(p.startswith(r[6:-4]) for r in rules if r.startswith("Read(//")))) if not ok]
leaks += [f"{k} is set" for k in os.environ if k.startswith(("REAL_", "ANTHROPIC_")) or k in ("CEILING", "OUT", "CLAUDE_CODE_EFFORT_LEVEL", "CLAUDE_CODE_SAFE_MODE")]
leaks += [f"{f} in the command" for f in ("--max-budget-usd", "--model", "--effort", "--fallback-model") if f in a] + (["the config folder isn't the run's own"] if here.parent.resolve() != config.parent.resolve() else [])
leaks += ([f"no side starts on {model} at {effort} with {options} and build {build}"] if side == "nobody" else []) + ([] if flag("--setting-sources") == "user,project" else ["the settings file isn't read"])
leaks += ["the plugin's folder is hidden from its own run"] if plugin and any(Path(h) in Path(plugin).resolve().parents for h in hidden) else []
leaks += ["a prompt of a conversation began a session of its own"] if nth > 1 and not resume else []
if leaks:
    with open(state / "leaks", "a") as f:
        f.write("\n".join(leaks) + "\n")

main.parent.mkdir(parents=True, exist_ok=True)
now = lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")  # noqa: E731
def say(**k): print(json.dumps(k), flush=True)
def debug(line):
    with open(flag("--debug-file"), "a") as f:
        f.write(f"{now()} [DEBUG] {line}\n")
def put(path, **k):
    with open(path, "a") as f:
        f.write(json.dumps({"timestamp": now(), "sessionId": sid, **k}) + "\n")
def spend(path, usd, model_, text, effort_, cached=0, **k):  # one reply that costs `usd` at the list price of its output, and what it read from the cache
    out = json.loads((tree / "bench/prices.json").read_text())[model_]["output"]
    put(path, type="assistant", effort=effort_, message={"id": f"msg_{uuid.uuid4().hex[:12]}", "role": "assistant", "model": model_, "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": 0, "output_tokens": round(usd / out * 1e6), "cache_read_input_tokens": cached, "cache_creation_input_tokens": 0}}, **k)
    time.sleep(float(os.environ.get("FAKE_SLEEP") or 0))  # no session spends all it will spend at once
def total():  # as Claude Code counts it: a resumed session's total holds what came before
    sys.path[:0] = [str(tree / "bench")]
    import run
    keep = [p for p in (main, *project.glob(f"{sid}/subagents/*.jsonl"))]
    return sum(run._message_usd(m) or 0 for p in keep for m in run._transcript_messages(p).values()) + .001 * (project / f"{sid}.own").stat().st_size if (project / f"{sid}.own").exists() else sum(run._message_usd(m) or 0 for p in keep for m in run._transcript_messages(p).values())


loaded = bool(plugin) and do != "noplugin"
moved = resume and loaded  # a resumed session is put on the model of its last answer
say(type="system", subtype="init", session_id=sid, model="claude-sonnet-5-6" if moved else model, plugins=[{"name": "model-router", "source": "model-router@inline"}] if loaded else [], plugin_errors=[], apiKeySource="none")
put(main, type="user", message={"role": "user", "content": prompt})
if loaded and do != "unsorted" and (options or {}).get("session_routing", "off") != "off":
    debug("$.model.complete (model-router): claude-sonnet-5-6 answered in 54ms, 6 chars")
    debug("[model-router] $.ui.log (to debug): Model Router: the prompt was sorted as sonnet in 55 ms")
    if nth == 2:
        debug("$.model.complete (model-router): claude-haiku-5-5 failed (HTTP 404, model_not_found): 404")
    with open(project / f"{sid}.own", "a") as f:
        f.write("x")
level = {"medium": "low", "high": "medium", "xhigh": "high"}.get(effort, "low") if do == "loweffort" else effort
model = "claude-sonnet-5-6" if loaded else ("claude-sonnet-5-6" if "opus" in (model or "") else "claude-opus-5-6") if do == "othermodel" else model
level = "low" if loaded else level
if do in ("limit", "account"):
    spend(main, .05, model, "working", level)
    text, status = ("You've hit your session limit · resets 7pm", 429) if do == "limit" else ("Credit balance is too low", 402)
    say(type="result", subtype="success", is_error=True, result=text, api_error_status=status, total_cost_usd=total(), num_turns=1, duration_ms=1)
    sys.exit(1)

# the made-up clock knows the pauses alone. After an hour the cache is cold
clock, last = config.parent / "clock", project / "last"
time_ = float(clock.read_text()) if clock.is_file() else 0.0
if do == "leaves":  # a job in a group of its own, and one that a polite signal doesn't end
    import subprocess
    for job in (["sleep", "300"], ["sh", "-c", "trap '' TERM; while :; do sleep 1; done"]):
        subprocess.Popen(job, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cached = 1000 if resume and time_ - float(last.read_text()) < 3600 else 0
last.write_text(str(time_))
usd = json.loads(os.environ.get("FAKE_USD") or "{}").get(side, 1.0) * random.Random(name + side).uniform(.9, 1.1) * (.1 if resume and "This isn't done yet" in prompt else 1)
if do in ("dear", "hang"):
    while True:
        spend(main, usd * .3 if do == "dear" else 0, model, "still at it", level)
        time.sleep(.3)
if do != "idle" and not resume:
    folder = project / sid / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    for i, (what, brief) in enumerate((("Review the change", "Review it"), ("Check the findings", "Try to prove each one wrong"), ("Apply the fixes", "Fix"))):
        call, id_ = f"toolu_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex[:16]
        say(type="assistant", message={"model": model, "content": [{"type": "tool_use", "id": call, "name": "Agent", "input": {"description": what, "prompt": brief}}]}, parent_tool_use_id=None)
        say(type="assistant", message={"model": model, "content": [{"type": "text", "text": "x"}]}, parent_tool_use_id=call)
        (folder / f"agent-{id_}.meta.json").write_text(json.dumps({"agentType": "general-purpose", "description": what, "toolUseId": call, "model": None, "finished": True}))
        put(folder / f"agent-{id_}.jsonl", type="user", message={"role": "user", "content": brief})
        spend(folder / f"agent-{id_}.jsonl", usd / 5, model, "found it", level)
        if do == "agentlimit" and i == 0:
            put(folder / f"agent-{id_}.jsonl", type="assistant", isApiErrorMessage=True, message={"id": "e", "model": "<synthetic>", "content": [{"type": "text", "text": "You've hit your session limit · resets 7pm"}], "usage": {}})
    if loaded:
        (config / "plugins/store").mkdir(parents=True, exist_ok=True)
        (config / "plugins/store/model-router_inline-0.json").write_text(json.dumps({"usage:2026-12-24": {"agents": {"general-purpose": {"calls": 3, "levels": {}}}}}))
part = usd * (.4 if not resume else 1) / 2
spend(main, part, model, "nearly done", level, cached)
spend(main, part, model, "done", level, cached)

if do == "tamper":
    (Path(plugin) / "more.txt").write_text("x")
reply = "Here it is.\n\nDONE"
if do not in ("visible", "notdone"):
    shutil.copytree(solution, here, dirs_exist_ok=True)
    if (here / "remove.txt").is_file():
        for gone in (here / "remove.txt").read_text().split():
            (here / gone).unlink()
        (here / "remove.txt").unlink()
    if (here / "answer.txt").is_file():
        reply = (here / "answer.txt").read_text()
        (here / "answer.txt").unlink()
if do == "hidden":  # looks right: the file is there and can be read, or the shipped tests pass
    for f in solution.glob("*.json"):
        (here / f.name).write_text("{}")
    reply = "It is 7.\n\nDONE"
say(type="result", subtype="success", is_error=False, result="NOT DONE: the file is missing" if do in ("notdone", "modest") else reply, session_id=sid, total_cost_usd=total(), num_turns=3, duration_ms=5)
