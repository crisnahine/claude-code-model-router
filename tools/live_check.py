"""Runs one headless Claude Code session on a real model with the plugin loaded, and fails unless the main session
handed a small job to an agent, the agent ran on the model standard work gets (Haiku in a Haiku session, else Sonnet) and wrote a file through its shell, and the plugin read that
write. The model is billed: the session's cost is printed, and capped with --max-budget-usd.

The credential is CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY (with ANTHROPIC_BASE_URL, if set) or the federation
variables, taken from this process's environment; an empty one counts as unset, and with more than one Claude Code
takes the API key first. No other Claude or Anthropic setting, and no login, reaches the session. --scripted runs
the same session and checks against tools/live_probe.py's local endpoint, with no model and no credential. The
agent's shell is PowerShell on Windows and wherever pwsh is on PATH, else Bash. Run from the repository root:
python3 tools/live_check.py --scripted
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import live_probe
import record
from headless import run_limited, session_env, sigterm_exits

PLUGIN = live_probe.PLUGIN
CREDENTIALS = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_FEDERATION_RULE_ID",
               "ANTHROPIC_ORGANIZATION_ID", "ANTHROPIC_IDENTITY_TOKEN_FILE", "ANTHROPIC_IDENTITY_TOKEN", "ANTHROPIC_WORKSPACE_ID")
SESSION_TIMEOUT, VERSION_TIMEOUT = live_probe.SESSION_TIMEOUT, live_probe.VERSION_TIMEOUT  # seconds; CI's live job fits two of each, with its setup, in 20 minutes
NOTES = {"alpha.txt": "one\ntwo\nthree\n", "beta.txt": "four\nfive\n"}
OUTPUT = "made.txt"  # the file live_probe.py's scripted agent writes, so --scripted needs no command of its own
PROMPT = ("Hand the job below to one agent with the Agent tool and wait for its report; don't do the job yourself.\n\n"
          "Job: in this project, count the lines of each .txt file in the notes folder. Then, with one shell command, "
          f"write {OUTPUT} in the project folder: one line per file as `<name>: <lines>`, sorted by name, then a last "
          "line `total: <sum>`. Report what the file holds.")


def events(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def tool_uses(rows: list[dict], parent: str | None) -> list[dict]:
    """The tool calls in the assistant messages sent under `parent` (None for the main session)."""
    return [block for row in rows if row.get("type") == "assistant" and row.get("parent_tool_use_id") == parent
            for block in (row.get("message") or {}).get("content") or []
            if isinstance(block, dict) and block.get("type") == "tool_use"]


def jsonl(paths: list[str]) -> list[dict]:
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            rows += events(handle.read())
    return rows


def credentials(environ: dict) -> dict:
    """The credential variables that are set; an empty value would still outrank a token further down."""
    return {name: environ[name] for name in CREDENTIALS if environ.get(name)}


def last_result(rows: list[dict]) -> dict:
    return next((row for row in reversed(rows) if row.get("type") == "result"), {})


def judge(rows: list[dict], kept: list[dict], transcript: list[dict], returncode: int | None, wrote: bool, shell: str,
          timed_out: bool = False, model: str = "haiku") -> tuple[dict, list[str]]:
    """The five checks, in print order, from the session's output rows, the plugin's record of the conversation and the
    transcript, and the agents the session started."""
    result = last_result(rows)
    family = "haiku" if "haiku" in model.lower() else "sonnet"  # standard work runs on Sonnet except in a Haiku session
    calls = [call for call in tool_uses(rows, None) if call.get("name") == "Agent"]
    ids = {call.get("id") for call in calls}
    resolved = {part.get("tool_use_id"): str(row["tool_use_result"].get("resolvedModel"))
                for row in rows if row.get("type") == "user" and isinstance(row.get("tool_use_result"), dict)
                and "resolvedModel" in row["tool_use_result"]
                for part in (row.get("message") or {}).get("content") or []
                if isinstance(part, dict) and part.get("tool_use_id") in ids}
    # The main session may start more agents, such as a reviewer on a stronger model; the writer is the one checked.
    writers = [parent for parent in ids if any(call.get("name") == shell for call in tool_uses(rows, parent))]
    ran_on = [resolved.get(parent, "none") for parent in writers]
    # What a mod adds to a result or a prompt is part of the row that carries it.
    texts = [json.dumps(row) for row in transcript if "pluginRow" not in row]
    told = any(live_probe.TOLD_MAIN in text and OUTPUT in text for text in texts)
    asked = any(live_probe.ASKED_MAIN in text for text in texts)
    edited = any((book.get("work") or {}).get("edited") for book in kept)
    checks = {
        "the session ended without an error" + (f" (timed out after {SESSION_TIMEOUT} s)" if timed_out else ""):
            returncode == 0 and result.get("subtype") == "success"
            and not result.get("is_error"),
        "the main session started an agent": bool(calls),
        f"the agent that wrote the file ran on {family.title()} (resolvedModel {', '.join(ran_on) or 'none'})":
            bool(ran_on) and all(ran.startswith(f"claude-{family}-") for ran in ran_on),
        f"the agent's {shell} wrote {OUTPUT} in the project": wrote and bool(writers),
        f"the plugin saw the write (told about {OUTPUT}: {told}, Stop check asked: {asked}, on its record: {edited})":
            (told or asked) and edited,
    }
    agents = [f"{call.get('input', {}).get('subagent_type') or 'general-purpose'} on {resolved.get(call.get('id'), 'none')}"
              for call in calls]
    return checks, agents


def run(claude: str, args: argparse.Namespace, given: dict) -> int:
    powershell = args.shell == "powershell" or (args.shell == "auto" and (os.name == "nt" or bool(shutil.which("pwsh"))))
    shell = "PowerShell" if powershell else "Bash"
    # A runner's temp folder has an 8.3 short name (RUNNER~1), and Claude Code denies a shell that writes under one.
    home = os.path.realpath(tempfile.mkdtemp())
    try:
        work = os.path.join(home, "work")
        os.makedirs(os.path.join(work, "notes"))
        subprocess.run(["git", "init", "-q", work], check=True)  # what a shell changed is read from Git
        for name, text in NOTES.items():
            with open(os.path.join(work, "notes", name), "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        config = os.path.join(home, "config")
        env = session_env(home, config, given)
        denied = ["Write", "Edit", "NotebookEdit"]
        if powershell:
            # Denying Bash turns the PowerShell tool off unless it is asked for by name.
            env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"
            denied.append("Bash")
        # The prompt goes on stdin: an npm shim on Windows is a .cmd file, and cmd.exe would parse it as arguments.
        argv = [claude, "-p", "--output-format", "stream-json", "--verbose", "--model", args.model,
                "--max-budget-usd", args.max_budget_usd, "--permission-mode", "dontAsk",
                "--allowedTools", "Agent", shell, "Read", "Glob", "--disallowedTools", *denied,
                "--strict-mcp-config", "--setting-sources", "project", "--plugin-dir", os.path.abspath(args.plugin_dir)]
        done, timed_out = run_limited(argv, SESSION_TIMEOUT, PROMPT, cwd=work, env=env)
        rows = events(done.stdout)
        init = next((row for row in rows if row.get("type") == "system" and row.get("subtype") == "init"), {})
        result = last_result(rows)
        session = str(init.get("session_id") or result.get("session_id") or "")
        kept = [book for folder in sorted(Path(config).glob("projects/*")) for book in record.books(folder)]
        transcript = jsonl(glob.glob(os.path.join(config, "projects", "*", f"{glob.escape(session)}.jsonl"))) if session else []
        wrote = os.path.exists(os.path.join(work, OUTPUT))
        version = run_limited([claude, "--version"], VERSION_TIMEOUT, env=env)[0].stdout.strip() or "unknown"
    finally:
        shutil.rmtree(home, ignore_errors=True)

    checks, agents = judge(rows, kept, transcript, None if timed_out else done.returncode, wrote, shell, timed_out,
                           args.model)
    print(f"{'Scripted: ' if args.scripted else ''}{platform.system()} {platform.release()}, Python {platform.python_version()}, "
          f"Claude Code {version}, exit {'timed out' if timed_out else done.returncode}, cost ${result.get('total_cost_usd', '?')}")
    print(f"main session on {init.get('model')} (apiKeySource {init.get('apiKeySource')}); agents: {', '.join(agents) or 'none'}")
    for model, use in (result.get("modelUsage") or {}).items():
        print(f"usage {model}:", json.dumps({key: use.get(key) for key in (
            "inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens", "costUSD", "costBasis")}))
    for name, passed in checks.items():
        print("PASS" if passed else "FAIL", name)
    if not all(checks.values()):
        print("agent calls:", json.dumps([call.get("input") for call in tool_uses(rows, None) if call.get("name") == "Agent"])[:1500])
        print("record:", json.dumps(kept[-1:])[:2000])
        print("result:", json.dumps({key: result.get(key) for key in ("subtype", "is_error", "result", "num_turns")})[:1500])
        print("stderr:", done.stderr[-1500:])
    return 0 if all(checks.values()) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--scripted", action="store_true", help="play the model with live_probe.py's local endpoint")
    parser.add_argument("--plugin-dir", default=PLUGIN, help="the plugin to load (default: this repository's)")
    parser.add_argument("--shell", choices=("auto", "bash", "powershell"), default="auto")
    parser.add_argument("--model", default="haiku", help="the main session's model; the agent is expected on Haiku in a Haiku session, else on Sonnet")
    parser.add_argument("--max-budget-usd", default="0.25")
    args = parser.parse_args()
    claude = shutil.which("claude")
    if not claude:
        print("claude is not on PATH")
        return 2
    if not args.scripted:
        given = credentials(os.environ)
        if not {"CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_FEDERATION_RULE_ID"} & set(given):
            print("No credential: set CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY or the ANTHROPIC_* federation variables.")
            return 1
        return run(claude, args, given)
    server = live_probe.LocalServer(("127.0.0.1", 0), live_probe.Endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        return run(claude, args, {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}",
                                  "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key"})
    finally:
        server.shutdown()


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main())
