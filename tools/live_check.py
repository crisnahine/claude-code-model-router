"""Runs one headless Claude Code session on a real model with the plugin loaded, and fails unless the main session
handed a small job to an agent, the agent ran on Haiku and wrote a file through its shell, and the plugin read that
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
import signal
import subprocess
import sys
import tempfile
import threading

import live_probe

PLUGIN = live_probe.PLUGIN
CREDENTIALS = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_FEDERATION_RULE_ID",
               "ANTHROPIC_ORGANIZATION_ID", "ANTHROPIC_IDENTITY_TOKEN_FILE")
SESSION_TIMEOUT, VERSION_TIMEOUT = 300, 30  # seconds; CI's live job fits two of each, with its setup, in 20 minutes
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


def _text(value) -> str:
    """What a timed-out run left on a pipe; subprocess may hand it back as bytes."""
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value or ""


def kill_tree(proc, windows: bool) -> None:
    """Ends the process and everything it started: on Windows the child is cmd.exe running the .cmd shim."""
    try:
        if windows:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=10)
        else:
            os.killpg(proc.pid, getattr(signal, "SIGKILL", signal.SIGTERM))  # the child leads its own session
    except (OSError, subprocess.SubprocessError):
        proc.kill()


def run_limited(argv: list[str], timeout: int, input: str | None = None, windows: bool = os.name == "nt", **kwargs):
    """subprocess.run with a limit that ends the whole process tree. Returns the result and whether it timed out; the
    output is what was read, and a tree that still holds the pipes 10 s after the kill costs the rest of it."""
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                            errors="replace", start_new_session=not windows, **kwargs)
    try:
        out, err = proc.communicate(input, timeout=timeout)
        return subprocess.CompletedProcess(argv, proc.returncode, out, err), False
    except subprocess.TimeoutExpired:
        kill_tree(proc, windows)
    try:
        out, err = proc.communicate(timeout=10)
    except subprocess.TimeoutExpired as exc:
        out, err = _text(exc.stdout), _text(exc.stderr)
    return subprocess.CompletedProcess(argv, -1, out, err), True


def last_result(rows: list[dict]) -> dict:
    return next((row for row in reversed(rows) if row.get("type") == "result"), {})


def judge(rows: list[dict], ledger: list[dict], transcript: list[dict], returncode: int | None, wrote: bool, shell: str,
          timed_out: bool = False) -> tuple[dict, list[str]]:
    """The five checks, in print order, from the session's output rows, the plugin's ledger and the transcript, and the
    agents the session started."""
    result = last_result(rows)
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
    notes = [str(row["attachment"].get("content")) for row in transcript
             if row.get("type") == "attachment" and isinstance(row.get("attachment"), dict)
             and row["attachment"].get("type") == "hook_additional_context"]
    told = any(live_probe.TOLD_MAIN in note and OUTPUT in note for note in notes)
    asked = any(live_probe.ASKED_MAIN in note for note in notes)
    gates = sorted(str(row.get("kind")) for row in ledger if row.get("event") == "gate")
    checks = {
        "the session ended without an error" + (f" (timed out after {SESSION_TIMEOUT} s)" if timed_out else ""):
            returncode == 0 and result.get("subtype") == "success"
            and not result.get("is_error"),
        "the main session started an agent": bool(calls),
        f"the agent that wrote the file ran on Haiku (resolvedModel {', '.join(ran_on) or 'none'})":
            bool(ran_on) and all(model.startswith("claude-haiku-") for model in ran_on),
        f"the agent's {shell} wrote {OUTPUT} in the project": wrote and bool(writers),
        f"the plugin read the shell row (told about {OUTPUT}: {told}, Stop check asked: {asked}, gates {gates})":
            (told or asked) and bool({"report", "verify"} & set(gates)),
    }
    agents = [f"{call.get('input', {}).get('subagent_type') or 'general-purpose'} on {resolved.get(call.get('id'), 'none')}"
              for call in calls]
    return checks, agents


def run(claude: str, args: argparse.Namespace, given: dict) -> int:
    powershell = args.shell == "powershell" or (args.shell == "auto" and (os.name == "nt" or bool(shutil.which("pwsh"))))
    shell = "PowerShell" if powershell else "Bash"
    # A runner's temp folder has an 8.3 short name (RUNNER~1), and Claude Code denies a shell that writes under one.
    home = os.path.realpath(tempfile.mkdtemp())
    work = os.path.join(home, "work")
    os.makedirs(os.path.join(work, "notes"))
    for name, text in NOTES.items():
        with open(os.path.join(work, "notes", name), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    config = os.path.join(home, "config")
    env = {name: value for name, value in os.environ.items() if not name.upper().startswith(("ANTHROPIC_", "CLAUDE"))}
    env.update(given, HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=config,
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1", DISABLE_AUTOUPDATER="1",
               CLAUDE_CODE_DISABLE_CLAUDE_MDS="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
               # Keeps the credential out of the model's shell. The hooks lose CLAUDE_CONFIG_DIR too and keep CLAUDE_PLUGIN_DATA.
               CLAUDE_CODE_SUBPROCESS_ENV_SCRUB="1")
    denied = ["Write", "Edit", "NotebookEdit"]
    if powershell:
        # Denying Bash turns the PowerShell tool off unless it is asked for by name.
        env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"
        denied.append("Bash")
    try:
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
        ledger = jsonl(glob.glob(os.path.join(config, "**", "ledger.jsonl"), recursive=True))
        transcript = jsonl(glob.glob(os.path.join(config, "projects", "*", f"{glob.escape(session)}.jsonl"))) if session else []
        wrote = os.path.exists(os.path.join(work, OUTPUT))
        version = run_limited([claude, "--version"], VERSION_TIMEOUT, env=env)[0].stdout.strip() or "unknown"
    finally:
        shutil.rmtree(home, ignore_errors=True)

    checks, agents = judge(rows, ledger, transcript, None if timed_out else done.returncode, wrote, shell, timed_out)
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
        print("ledger:", json.dumps(ledger)[:2000])
        print("result:", json.dumps({key: result.get(key) for key in ("subtype", "is_error", "result", "num_turns")})[:1500])
        print("stderr:", done.stderr[-1500:])
    return 0 if all(checks.values()) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scripted", action="store_true", help="play the model with live_probe.py's local endpoint")
    parser.add_argument("--plugin-dir", default=PLUGIN, help="the plugin to load (default: this repository's)")
    parser.add_argument("--shell", choices=("auto", "bash", "powershell"), default="auto")
    parser.add_argument("--model", default="haiku", help="the main session's model")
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
    server = live_probe.ThreadingHTTPServer(("127.0.0.1", 0), live_probe.Endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        return run(claude, args, {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}",
                                  "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key"})
    finally:
        server.shutdown()


if __name__ == "__main__":
    sys.exit(main())
