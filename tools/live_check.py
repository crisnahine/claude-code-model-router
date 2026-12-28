"""Runs one headless Claude Code session on a real model with the plugin loaded, and fails unless the main session
handed a small job to an agent, the agent ran on a model the small job calls for (Haiku or Sonnet, whatever the session runs on) and wrote a file through its shell, and the plugin read that
write. The model is billed: the session's cost is printed, and capped with --max-budget-usd.

The credential is CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY, taken from this process's environment. An empty one counts as unset, and
with both set Claude Code takes the API key. No other Claude or Anthropic setting, and no login, reaches the session. --scripted runs the same session and checks against tools/live_probe.py's local endpoint, with no model and no credential. The
agent's shell is PowerShell on Windows and wherever pwsh is on PATH, else Bash. Run from the repository root:
python3 tools/live_check.py --scripted
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import live_probe
import record
from headless import run_limited, sigterm_exits, throwaway, versions
from local_session import PLUGIN, serving

CREDENTIALS = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY")
SESSION_TIMEOUT = live_probe.SESSION_TIMEOUT  # CI's live job fits two of these, with its setup, in 20 minutes
NOTES = {"alpha.txt": "one\ntwo\nthree\n", "beta.txt": "four\nfive\n"}
OUTPUT = live_probe.MADE  # the file live_probe.py's scripted agent writes, so --scripted needs no command of its own
PROMPT = ("Hand the job below to one agent with the Agent tool and wait for its report; don't do the job yourself.\n\n"
          "Job: in this project, count the lines of each .txt file in the notes folder. Then, with one shell command, "
          f"write {OUTPUT} in the project folder with two lines: `LINES = {{...}}`, each file's name with its number of lines, and "
          "`print(sum(LINES.values()))`. Report what the file holds.")


def tool_uses(rows: list[dict], parent: str | None) -> list[dict]:
    """The tool calls in the assistant messages sent under `parent` (None for the main session)."""
    return [block for row in rows if row.get("type") == "assistant" and row.get("parent_tool_use_id") == parent
            for block in (row.get("message") or {}).get("content") or []
            if isinstance(block, dict) and block.get("type") == "tool_use"]


def last_result(rows: list[dict]) -> dict:
    return next((row for row in reversed(rows) if row.get("type") == "result"), {})


def judge(rows: list[dict], kept: list[dict], transcript: list[dict], returncode: int, wrote: bool, shell: str,
          timed_out: bool = False) -> tuple[dict, list[str]]:
    """The five checks, in print order, from the session's output rows, the plugin's record of the conversation and the
    transcript, and the agents the session started."""
    result = last_result(rows)
    calls = [call for call in tool_uses(rows, None) if call.get("name") == "Agent"]
    ids = {call.get("id") for call in calls}
    resolved = {part.get("tool_use_id"): str(row["tool_use_result"].get("resolvedModel"))
                for row in rows if row.get("type") == "user" and isinstance(row.get("tool_use_result"), dict)
                and "resolvedModel" in row["tool_use_result"]
                for part in (row.get("message") or {}).get("content") or []
                if isinstance(part, dict) and part.get("tool_use_id") in ids}
    # The main session may start more agents, such as a reviewer on a stronger model; the writer, the first whose command names the file, is the one checked.
    writers = [call.get("id") for call in calls if any(use.get("name") == shell and OUTPUT in json.dumps(use.get("input")) for use in tool_uses(rows, call.get("id")))][:1]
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
        f"the agent that wrote the file ran on Haiku or Sonnet (resolvedModel {', '.join(ran_on) or 'none'})":
            bool(ran_on) and all(ran.startswith(("claude-haiku-", "claude-sonnet-")) for ran in ran_on),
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
    with throwaway(given) as (home, work, env):
        os.makedirs(os.path.join(work, "notes"))
        for name, text in NOTES.items():
            Path(work, "notes", name).write_text(text, encoding="utf-8")
        denied = ["Write", "Edit", "NotebookEdit"]
        if powershell:
            # Denying Bash turns the PowerShell tool off unless it is asked for by name.
            env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"
            denied.append("Bash")
        # The prompt goes on stdin: an npm shim on Windows is a .cmd file, and cmd.exe would parse it as arguments.
        argv = [claude, "-p", "--output-format", "stream-json", "--verbose", "--model", args.model,
                "--max-budget-usd", args.max_budget_usd, "--permission-mode", "dontAsk",
                "--allowedTools", "Agent", shell, "Read", "Glob", "--disallowedTools", *denied,
                "--strict-mcp-config", "--setting-sources", "project", "--plugin-dir", PLUGIN]
        done, timed_out = run_limited(argv, SESSION_TIMEOUT, PROMPT, cwd=work, env=env)
        config = Path(home, "config")
        kept = record.books(config)
        transcript = [row for path in config.glob("projects/*/*.jsonl") for row in record.rows(path.read_text(encoding="utf-8"))]
        wrote = os.path.exists(os.path.join(work, OUTPUT))

    rows = record.rows(done.stdout)
    init = next((row for row in rows if row.get("type") == "system" and row.get("subtype") == "init"), {})
    result = last_result(rows)
    checks, agents = judge(rows, kept, transcript, done.returncode, wrote, shell, timed_out)
    print(f"{'Scripted: ' if args.scripted else ''}{versions(claude)}, exit {'timed out' if timed_out else done.returncode}, cost ${result.get('total_cost_usd', '?')}")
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
    parser.add_argument("--shell", choices=("auto", "bash", "powershell"), default="auto")
    parser.add_argument("--model", default="haiku", help="the main session's model")
    parser.add_argument("--max-budget-usd", default="0.25")
    args = parser.parse_args()
    claude = shutil.which("claude")
    if not claude:
        print("claude is not on PATH")
        return 2
    if args.scripted:
        with serving(live_probe.Endpoint) as given:
            return run(claude, args, given)
    given = {name: os.environ[name] for name in CREDENTIALS if os.environ.get(name)}  # an empty one would still outrank a token
    if not given:
        print(f"No credential: set {' or '.join(CREDENTIALS)}.")
        return 1
    return run(claude, args, given)


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main())
