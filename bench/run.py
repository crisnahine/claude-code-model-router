"""Run bench tasks under each configuration through headless Claude Code and append one JSON line per run.

Example:
  python3 bench/run.py --tasks lookup-retry-limit bugfix-pagination --configs plugin defaults haiku-high \\
      --runs 1 --budget 0.5 --max-total 3 --batch example-1 --out bench/results/example-1.jsonl
"""
from __future__ import annotations

import argparse
import ast
import datetime
import filecmp
import functools
import hashlib
import json
import math
import os
import random
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple, Optional

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent
PLUGIN = ROOT / "plugins" / "model-router"
sys.path.insert(0, str(PLUGIN / "scripts"))
from modelrouter.ledger import read as read_ledger  # noqa: E402
import quality  # noqa: E402
import rowfile  # noqa: E402
ROW_SCHEMA = rowfile.SCHEMA
CLASSES = ("lookup", "implementation", "bugfix", "cross-module", "security-review", "root-cause", "design", "research",
           "document", "analysis", "operations", "redo")

# Every run starts from one environment: nothing a parent session, its plugins or the shell's subagent and effort settings
# put there, except provider switches and token auth; a configuration adds its own.
CLEARED = ("CLAUDE_CODE_", "CLAUDECODE", "CLAUDE_PLUGIN_", "CLAUDE_PROJECT_DIR")
KEPT = ("CLAUDE_CODE_USE_",)
KEPT_EXACT = ("CLAUDE_CODE_OAUTH_TOKEN",)
# The plugin's settings.PROVIDERS as switch names; other CLAUDE_CODE_USE_* switches pick no provider.
PROVIDERS = tuple(f"CLAUDE_CODE_USE_{p}" for p in ("BEDROCK", "VERTEX", "FOUNDRY", "ANTHROPIC_AWS",
                                                    "ANTHROPIC_GOOGLE_CLOUD", "MANTLE"))
# What an arm runs on or sends. A provider switch keeps them: Bedrock and Vertex take model IDs from the pins.
# ANTHROPIC_BASE_URL stays, so a gateway's token goes nowhere else.
STEERING = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_", "ANTHROPIC_SMALL_FAST_MODEL", "ANTHROPIC_BETAS",
            "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_CUSTOM_MODEL_OPTION", "DISABLE_PROMPT_CACHING", "MAX_THINKING_TOKENS")
ISOLATION = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
# dontAsk lets the file tools read the work dir without a rule and denies the rest; Edit rules cover Write too
# (https://code.claude.com/docs/en/permissions). A bare Read or Edit would approve them anywhere on the machine.
TOOLS = ("Bash", "Edit(./**)")  # ./ is the session's current directory, so `command` anchors it to the work folder
# A workflow task's script runs through the Workflow tool, which needs Read for a script given by path
# (https://code.claude.com/docs/en/workflows.md); scoped like Edit, so the file tools still reach only the work dir.
WORKFLOW_TOOLS = ("Workflow", "Read(./**)")
# Bash runs in the OS sandbox and is approved there without a prompt (https://code.claude.com/docs/en/sandboxing).
SANDBOX = {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False, "failIfUnavailable": True}
# The sandbox reads most of the machine by default and has no built-in credential list.
CREDENTIAL_FILES = ("~/.ssh", "~/.aws", "~/.azure", "~/.config/gcloud", "~/.config/gh", "~/.docker", "~/.gnupg",
                    "~/.kube", "~/.netrc", "~/.npmrc", "~/.pypirc", "~/.git-credentials", "~/.claude", "~/.claude.json",
                    "~/.config/model-router-bench/api-key", "~/.config/model-router-bench/token")
# Where Claude Code reads managed settings from (https://code.claude.com/docs/en/managed-settings.md).
MANAGED_SETTINGS = ("/Library/Application Support/ClaudeCode/managed-settings.json",
                    "/Library/Application Support/ClaudeCode/managed-settings.d",
                    "/Library/Managed Preferences/com.anthropic.claudecode.plist",
                    "/etc/claude-code/managed-settings.json", "/etc/claude-code/managed-settings.d",
                    "C:\\Program Files\\ClaudeCode\\managed-settings.json", "C:\\Program Files\\ClaudeCode\\managed-settings.d")
AUTH = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY")
# Every run's scratch folder sits here, so one sandbox rule hides the others' work from it. Short and unresolved:
# the run's CLAUDE_CODE_TMPDIR is its scratch folder, and one over about 30 bytes falls back to the shared temp folder.
RUNS = (Path("/tmp") / f"mrb-{os.getuid()}" if hasattr(os, "getuid")
        else Path(tempfile.gettempdir()) / "mrb")
VAR_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # what sandbox.credentials.envVars accepts
# A subagent_type is model-written and reaches the page, so anything else counts as "invalid".
AGENT_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
# The shell's directories can name the checkout, whose tasks hold the reference answers.
DROPPED = ("PWD", "OLDPWD")
# The plugin reads EVAL_MODEL_ROUTER_DELEGATION ahead of its delegation option; a configuration's own env still sets it.
EVAL = "EVAL_"
# A configuration's `"prompt": "plain"` sends the brief alone, so a run is told nothing about delegating.
PLAIN = "{brief}"
# A task.json "shape" replaces the default delegating prompt, `coordinate`, with one made for that kind of task.
SHAPES = {
    "coordinate": ("You coordinate the task below. Hand the reading, editing and checking to subagents with the Agent "
                   "tool, as many as the work needs, and check what they return before you answer; don't read or edit "
                   "the files yourself. When the work is done, reply with the final answer.\n\nTask: {brief}"),
    "redo": ("Hand the task below to a subagent with the Agent tool and wait for its answer; don't do the work "
             "yourself, but do run any check the task names and send the work back when the task says to. When "
             "the work is done, reply with its final answer.\n\nTask: {brief}"),
    "fanout": ("Give each question in the task below to its own subagent with the Agent tool, all started at once, and "
               "wait for their answers; don't look up the answers yourself. Then write the answer file the task "
               "asks for from what they found, and reply with its contents.\n\nTask: {brief}"),
    "plan-build": ("Hand each step of the task below to a subagent with the Agent tool, one step at a time and in "
                   "order, giving each one what the steps before it decided; don't do the work yourself. When "
                   "the last step returns, reply with its final answer.\n\nTask: {brief}"),
    "workflow": ("Do the task below with one Workflow tool call: write a short script with one `agent()` stage for "
                 "each step of the task, run it and wait for it to finish; don't do the work yourself. When it "
                 "returns, reply with what it returned.\n\nTask: {brief}"),
}
PROMPT = SHAPES["coordinate"]


def load_tasks() -> list[dict]:
    tasks = []
    for folder in sorted(p for p in (BENCH / "tasks").iterdir() if (p / "task.json").is_file()):
        task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
        if "revision" not in task:
            raise ValueError(f"{folder / 'task.json'}: has no revision")
        if type(task["revision"]) is not int:  # JSON true and false load as bools, which are ints
            raise ValueError(f"{folder / 'task.json'}: revision {json.dumps(task['revision'])} is not an integer")
        if task["revision"] < 0:
            raise ValueError(f"{folder / 'task.json'}: revision {task['revision']} is negative")
        tasks.append({**task, "id": folder.name, "dir": folder})
    return tasks


CONFIG_KEYS = {"id", "description", "plugin", "judged", "control", "env", "effort", "model", "prompt", "patch"}
EFFORTS = ("low", "medium", "high", "xhigh", "max")


def check_config(config: dict) -> None:
    """Raises ValueError for a key a run would ignore or a value it would send wrong."""
    name = config.get("id")
    if not isinstance(name, str) or not name:
        raise ValueError(f"a configuration has no id: {config!r}")
    if set(config) - CONFIG_KEYS:
        raise ValueError(f"`{name}` has keys run.py doesn't read: {', '.join(sorted(set(config) - CONFIG_KEYS))}")
    if "effort" in config and config["effort"] not in EFFORTS:
        raise ValueError(f"`{name}`: effort is one of {', '.join(EFFORTS)}")
    if "model" in config and not (isinstance(config["model"], str) and config["model"]):
        raise ValueError(f"`{name}`: model is a name")
    if "prompt" in config and config["prompt"] != "plain":
        raise ValueError(f"`{name}`: prompt can only be \"plain\"")
    patch = config.get("patch", [])
    if patch and not config.get("plugin"):
        raise ValueError(f"`{name}`: a patch applies to the plugin, so it needs \"plugin\": true")
    if not isinstance(patch, list) or not all(
            isinstance(p, dict) and set(p) == {"file", "old", "new"} and all(isinstance(v, str) for v in p.values())
            and p["old"] and p["old"] != p["new"] for p in patch):
        raise ValueError(f"`{name}`: patch is a list of {{file, old, new}} with an old text that is not empty or the new one")


def load_configs(extra: Path | None = None) -> list[dict]:
    """The shipped configurations, then those in the `extra` file; every id is new."""
    configs = json.loads((BENCH / "configs.json").read_text(encoding="utf-8"))
    if extra:
        added = json.loads(Path(extra).read_text(encoding="utf-8"))
        if not isinstance(added, list):
            raise ValueError(f"{extra} is not a list of configurations")
        configs += added
        for config in added:
            check_config(config)
    names = [c["id"] for c in configs]
    if len(set(names)) != len(names):
        raise ValueError(f"configuration ids used twice: {', '.join(sorted({n for n in names if names.count(n) > 1}))}")
    return configs


def prompt(task: dict, config: dict | None = None) -> str:
    """The prompt that has the session coordinate subagents, as the task's `shape` says, or the brief alone for a
    configuration whose prompt is plain."""
    if (config or {}).get("prompt") == "plain":
        return PLAIN.format(brief=task["brief"])
    return (SHAPES[task["shape"]] if "shape" in task else PROMPT).format(brief=task["brief"])


def _plugin_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")


def plugin_hash(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in _plugin_files(folder):
        digest.update(path.relative_to(folder).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()[:16]


def apply_patch(folder: Path, patch: list[dict]) -> None:
    """Replaces each `old` text with its `new` in the file under `folder`, in order, raising ValueError unless `old` is
        in the file exactly once."""
    root = folder.resolve()
    for item in patch:
        path = (root / item["file"]).resolve()
        if root not in path.parents or not path.is_file():
            raise ValueError(f"patch names {item['file']}, which is not a file of the plugin")
        text = path.read_bytes().decode("utf-8")
        old, new = item["old"], item["new"]
        found = text.count(old)
        if found == 0 and "\r\n" in text:  # a plugin checked out with CRLF line endings keeps them
            old, new = (t.replace("\r\n", "\n").replace("\n", "\r\n") for t in (old, new))
            found = text.count(old)
        if found != 1:
            raise ValueError(f"patch of {item['file']}: the old text is there {found} times, not once")
        path.write_bytes(text.replace(old, new).encode("utf-8"))


def freeze_plugin(source: Path = PLUGIN, patch: list[dict] | tuple = ()) -> tuple[str, str]:
    """A copy of the plugin made once at the start of a batch, so an edit or a checkout during it can't reach later
        runs, with `patch` applied, and the hash of what was copied; the caller removes the copy's folder, the parent of
        the path given."""
    target = Path(tempfile.mkdtemp(prefix="mrbench-plugin-")) / "model-router"
    try:
        # New times: macOS deletes temp files with an access time over 3 days old, and copy2 would keep the source's.
        shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"), copy_function=shutil.copy)
        apply_patch(target, list(patch))
    except BaseException:
        shutil.rmtree(target.parent, ignore_errors=True)
        raise
    return str(target), plugin_hash(target)


def patch_key(config: dict) -> str:
    """What names the plugin copy a configuration loads: its patch, so equal patches share one copy."""
    return json.dumps(config.get("patch") or [], sort_keys=True)


def frozen_copy(config: dict, options: dict) -> tuple[str | None, str | None]:
    """The frozen plugin folder and its hash for a configuration."""
    key = patch_key(config)
    if key in options.get("frozen", {}):
        return options["frozen"][key]
    if config.get("patch"):
        raise ValueError(f"no frozen copy of the plugin holds the patch of `{config['id']}`")
    return options.get("plugin_dir"), options.get("plugin_hash")


def plugin_intact(config: dict, options: dict) -> bool:
    """Whether the frozen copy a router configuration loads still hashes as it did when made; True for the others."""
    if not config.get("plugin"):
        return True
    folder, digest = frozen_copy(config, options)
    try:
        return folder is not None and Path(folder).is_dir() and plugin_hash(Path(folder)) == digest
    except OSError:  # a file gone between the listing and the read
        return False


def filed_as(row: dict, config: dict, options: dict) -> str | None:
    """Why a paid row stays out of the results: its plugin copy changed during the run, else `set_aside`."""
    return "plugin_changed" if not plugin_intact(config, options) else set_aside(row)


def copy_changed(config: dict, spent: float) -> int:
    print(f"stopped: the plugin copy `{config['id']}` loads has had a file added, changed or removed since this process "
          f"made it, so its runs would not test the plugin; ${spent:.4f} spent", file=sys.stderr)
    return 2


def plugin_version(folder: str | None) -> str | None:
    """The `version` in a plugin copy's manifest, None when it has none to read, so a paid run's row is still
    written."""
    try:
        version = json.loads((Path(folder) / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (TypeError, OSError, ValueError, KeyError):
        return None
    return version if isinstance(version, str) and version else None


def managed_settings() -> list[str]:
    """The managed settings sources on this machine; a run loads them whatever its own settings say."""
    return [p for p in MANAGED_SETTINGS if os.path.exists(p)]


def _plugin_name() -> str:
    return json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]


def _git_lines(*args: str) -> list[str]:
    res = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return res.stdout.splitlines() if res.returncode == 0 else []


def answer_paths(*extra: str | None) -> list[str]:
    """Every place this machine keeps task answers or graded runs, plus `extra`, each as given and resolved so a symlink
        such as macOS's /tmp can't get round it."""
    found = [ROOT]
    common = _git_lines("rev-parse", "--git-common-dir")
    if common:
        git_dir = (ROOT / common[0]).resolve()
        found += [git_dir, git_dir.parent if git_dir.name == ".git" else git_dir]
    found += [Path(line[len("worktree "):]) for line in _git_lines("worktree", "list", "--porcelain")
              if line.startswith("worktree ")]
    if hasattr(os, "getuid"):
        found.append(Path("/tmp") / f"claude-{os.getuid()}")
        if os.environ.get("CLAUDE_CODE_TMPDIR"):
            found.append(Path(os.environ["CLAUDE_CODE_TMPDIR"]) / f"claude-{os.getuid()}")
    found += [Path(p) for p in extra if p]
    return list(dict.fromkeys(str(q) for p in found for q in (p.absolute(), p.resolve())))


def _both(path: Path) -> list[str]:
    return list(dict.fromkeys([str(path), str(path.resolve())]))


def _under(path: str, folder: str) -> bool:
    return Path(path) == Path(folder) or Path(folder) in Path(path).parents


def settings(env: dict, hidden: list[str] | None = None, own: str | None = None) -> dict:
    """The one --settings JSON a run gets: credentials, the answers and other runs' scratch folders kept from
    sandboxed commands, and the answers kept from the file tools."""
    hidden = answer_paths() if hidden is None else hidden
    sandbox = {**SANDBOX,
               # The narrower allowRead re-opens the run's own folder under RUNS (https://code.claude.com/docs/en/sandboxing).
               "filesystem": {"denyRead": [*hidden, *_both(RUNS)], "allowRead": _both(Path(own)) if own else []},
               "credentials": {
                   "files": [{"path": path, "mode": "deny"} for path in CREDENTIAL_FILES],
                   "envVars": [{"name": name, "mode": "deny"} for name in sorted(env)
                               if is_secret(name, env[name]) and VAR_NAME.fullmatch(name)]}}
    # The sandbox doesn't cover the file tools; deny rules do, except over the run's own folder, since no rule
    # re-opens a denied path (https://code.claude.com/docs/en/permissions).
    rules = [f"{tool}(//{path.lstrip('/')}/**)" for path in hidden if not (own and _under(own, path))
             for tool in ("Read", "Edit")]
    return {"sandbox": sandbox, "permissions": {"deny": rules}}


def provider_on(env) -> bool:
    return any(env.get(k, "").strip().lower() in ("1", "true", "yes", "on") for k in PROVIDERS)


def _rule_path(path: str) -> str | None:
    """A path as a permission rule spells it after its `//`: POSIX form, which on Windows is `/c/Users/me` for
    `C:\\Users\\me` (https://code.claude.com/docs/en/permissions.md); None for a Windows path with no drive letter."""
    path = path.removeprefix("\\\\?\\")
    drive = re.match(r"([A-Za-z]):[\\/]", path)
    if drive:
        return "/" + drive.group(1).lower() + "/" + path[3:].replace("\\", "/")
    return None if "\\" in path or not path.startswith("/") else path


def anchored(tools: tuple, work: Path) -> tuple:
    """`tools` with each `Read(./**)` and `Edit(./**)` pinned to the work folder. `./` follows a Bash `cd`, which denied a
    Write once the session sat in a subfolder; `//` is an absolute path (https://code.claude.com/docs/en/permissions.md),
    given as spelled and resolved, since /tmp is /private/tmp on macOS. On Windows the path is in the page's POSIX
    form; a path with no such form keeps the relative rule."""
    spellings = [w for w in dict.fromkeys(_rule_path(str(p)) for p in (work.absolute(), work.resolve())) if w]
    out: list[str] = []
    for t in tools:
        if t.endswith("(./**)") and spellings:
            out += [f"{t[:-6]}(/{w}/**)" for w in spellings]
        else:
            out.append(t)
    return tuple(out)


def command(prompt: str, config: dict, options: dict, base_env: dict, shape: str = "single") -> tuple[list[str], dict]:
    provider = provider_on(base_env)
    env = {k: v for k, v in base_env.items()
           if k not in DROPPED and not k.upper().startswith(EVAL)
           and (k in KEPT_EXACT or k.startswith(KEPT) or not k.startswith(CLEARED)) and (provider or not k.startswith(STEERING))}
    env.update(ISOLATION)
    if options.get("config_dir"):
        # The run's own config folder: ~/.claude.json, settings, plugins and transcripts all live under it.
        env.update({"CLAUDE_CONFIG_DIR": options["config_dir"], "CLAUDE_CODE_PROJECT_DIR_NAME": "run"})
    if options.get("scratch"):
        # Else sandboxed commands get /tmp/claude-<uid>, which every session on the machine shares.
        env["CLAUDE_CODE_TMPDIR"] = options["scratch"]
    env.update(config.get("env", {}))
    cmd = [*options["claude"], "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--model", config.get("model", options["model"]),
           "--max-budget-usd", str(options["budget"]), "--setting-sources", "project", "--strict-mcp-config",
           "--permission-mode", "dontAsk",
           "--settings", json.dumps(settings(env, options.get("hidden"), options.get("scratch")))]
    if config.get("effort"):
        cmd += ["--effort", config["effort"]]
    if config.get("plugin"):
        cmd += ["--plugin-dir", frozen_copy(config, options)[0]]
    tools = TOOLS + (WORKFLOW_TOOLS if shape == "workflow" else ())
    if options.get("scratch"):
        tools = anchored(tools, Path(options["scratch"]) / "work")
        if hasattr(os, "getuid"):  # a sandboxed command's temp files land here, and the session reads them back
            tools += anchored(("Read(./**)",), Path(options["scratch"]) / f"claude-{os.getuid()}")
    return cmd + ["--allowedTools", *tools], env


LIMIT_RETRIES = 5
LIMIT_PAUSE = 60  # seconds before the first retry; each later pause is twice as long
API_ERROR_STOP = 3  # account errors, in a row, that stop the bench: the key or the account is wrong
# The messages Claude Code prints when the API refuses for a limit (https://code.claude.com/docs/en/errors.md).
_LIMIT_MESSAGE = (r"API Error: (?:Repeated )?(?:429|529)\b|Request rejected \(429\)|"
                  r"Server is temporarily limiting requests|You've hit your (?:session|weekly|Opus|Sonnet) limit")


# What Claude Code printed when the network went away (2026-11-22): an API Error naming a network code, or a
# dropped connection.
_NETWORK_MESSAGE = (r"API Error: [^\n]*\((?:ENOTFOUND|ENETUNREACH|ECONNRESET|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN)\)|"
                    r"API Error: (?:Can't reach the API server|No internet route)|Connection lost")


# What ends a run when the account can't pay or may not use the model, before or part-way through the task
# (https://code.claude.com/docs/en/errors.md, https://platform.claude.com/docs/en/api/errors.md).
_ACCOUNT_MESSAGE = (r"(?:API Error: \d{3}\b[^\n]*?)?(?:Credit balance (?:is )?too low|Usage credits ran out|"
                    r"You've hit your [^\n·]*?(?:spend limit|usage limit|shared budget)|"
                    r"You have reached your (?:specified )?(?:workspace )?API usage limits|Invalid API key|"
                    r"Failed to authenticate|OAuth token (?:revoked|has expired)|Your account is on hold|"
                    r"Your ANTHROPIC_API_KEY belongs to a disabled organization|This organization has been disabled|"
                    r"Your organization has disabled|There's an issue with the selected model|Model '[^'\n]*' not found)")


def refusal(row: dict) -> str | None:
    """Why the API didn't serve the task ("limit", "network", "api_error" or "api_rejected"), else None, read only from
        an errored run's status or Claude Code's own message, never from task text."""
    if not (row.get("is_error") or row.get("exit_code")):
        return None
    status = row.get("api_error_status")
    if status in (429, 529) or isinstance(status, int) and 500 <= status <= 599:
        return "limit"
    if row.get("api_error_status") in (401, 402, 403):  # authentication, billing, permission
        return "api_error"
    answer, stderr = str(row.get("answer") or ""), str(row.get("stderr") or "")
    for reason, message in (("limit", _LIMIT_MESSAGE), ("network", _NETWORK_MESSAGE), ("api_error", _ACCOUNT_MESSAGE)):
        # Claude Code 2.1.337 may put its warning mark, U+2237, in front of the message.
        if re.match(rf"\s*(?:\u2237\s*)?(?:{message})", answer) or re.search(message, stderr):
            return reason
    # Claude Code 2.1.332 reports a rejected 400 as subtype success, is_error, cost 0, 1 turn; a later turn is real work.
    if (row.get("total_cost_usd") == 0 and isinstance(status, int) and 400 <= status <= 499
            and (row.get("num_turns") or 0) <= 1):
        return "limit" if status in (408, 409) else "api_rejected"  # a timeout or a conflict clears on a retry
    # No spend means no model reply, so no tool ran.
    if row.get("total_cost_usd") == 0 and row.get("subtype") != "error_during_execution":
        return "api_error"
    return None


SECRET_NAMES = ("TOKEN", "KEY", "SECRET", "PASSWORD", "PASSWD", "PASSPHRASE", "AUTH", "CREDENTIAL", "WEBHOOK", "COOKIE")
SECRET_WORDS = {"PAT", "PASS", "DSN", "JWT"}
PASSWORD_IN_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^/\s:@]*:[^/\s@]+@")  # scheme://user:password@host


def is_secret(name: str, value: str = "") -> bool:
    """Whether an environment variable marks a credential, by its name or a password inside its URL value; PAT, PASS,
        DSN and JWT count only as whole words so PATH and PASSENGER_* stay, and a _PWD ending counts except for the
        shell's own PWD and OLDPWD."""
    upper = name.upper()
    return (any(w in upper for w in SECRET_NAMES) or upper.endswith("DATABASE_URL")
            or bool(SECRET_WORDS & set(re.split(r"[^A-Z0-9]+", upper)))
            or upper.endswith("PWD") and upper not in ("PWD", "OLDPWD")
            or upper.startswith(("ANTHROPIC_", "CLAUDE_CODE_OAUTH")) or bool(PASSWORD_IN_URL.search(value)))


def grading_env(env: dict) -> dict:
    """The environment a check runs in: the harness's own, minus credentials, since the check's process also runs
    the code a run left in the work dir."""
    return {k: v for k, v in env.items() if not is_secret(k, v)}


# A check exits 0 solved, 1 not solved, 2 broke; the launcher turns anything a check raises into 2, so its bugs can't read as wrong answers.
# It writes UTF-8 on any locale, since grade() decodes the output as UTF-8.
_LAUNCH = ("import runpy, sys, traceback\nsys.stdout.reconfigure(encoding='utf-8')\nsys.stderr.reconfigure(encoding='utf-8')\n"
           "sys.argv = sys.argv[1:]\ntry:\n"
           "    runpy.run_path(sys.argv[0], run_name='__main__')\nexcept SystemExit:\n    raise\n"
           "except BaseException:\n    traceback.print_exc()\n    sys.exit(2)\n")


# The result subtype of a run that --max-budget-usd stopped; its cost is cut off at the cap.
BUDGET_STOP = "error_max_budget_usd"


class Grade(NamedTuple):
    verdict: str  # "pass", "fail", "broken", or "stopped" for a run the bench itself stopped before the check finished
    reason: str  # the last line the check printed, or for a broken check the last line of its error
    check_hash: str  # the check's code, so a row says which check graded it
    sandbox: str | None = None  # what the check ran in: "sandbox-exec", "bwrap", or None for no sandbox
    score: Optional[dict] = None  # {"found", "of", "stray"} for a check that counts items, else None

    @property
    def passed(self) -> bool:
        return self.verdict == "pass"


NOT_HASHED = (b"from typing import Optional  # not hashed", b'SCORE_TAG = "##score "  # not hashed',
              b"    if score is not None:  # not hashed",
              b"        print(SCORE_TAG + json.dumps(score, sort_keys=True), flush=True)  # not hashed")


def _plain_value(node: ast.AST) -> bool:
    """A score value that only reads: a name, a constant, arithmetic of those, or `len` of a name."""
    if isinstance(node, (ast.Name, ast.Constant)):
        return True
    if isinstance(node, ast.UnaryOp):
        return _plain_value(node.operand)
    if isinstance(node, ast.BinOp):
        return _plain_value(node.left) and _plain_value(node.right)
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"
            and not node.keywords and len(node.args) == 1 and isinstance(node.args[0], ast.Name))


def _plain_score(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "score"
    return isinstance(node, ast.Dict) and all(k is not None and isinstance(k, ast.Constant) and _plain_value(v)
                                              for k, v in zip(node.keys, node.values))


def _without_overlaps(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """`spans` less any that overlaps another, which stay in the hash rather than be cut with stale offsets."""
    return [a for a in spans if not any(b is not a and a[0] < b[1] and b[0] < a[1] for b in spans)]


def _score_spans(data: bytes) -> list[tuple[int, int]]:
    """The byte spans of a `score=` argument of a `finish(` call, from the end of the argument before it: only the name
    `score` or a dict literal of names, constants, arithmetic and `len` of a name, which print a count and never
    change whether a run is solved."""
    try:
        tree = ast.parse(data)
    except (SyntaxError, ValueError):
        return []
    starts = [0]
    for m in re.finditer(rb"\r\n|\r|\n", data):
        starts.append(m.end())
    spans = []
    for call in ast.walk(tree):
        name = call.func.attr if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) \
            else call.func.id if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) else None
        if name != "finish":
            continue
        for kw in call.keywords:
            value = kw.value
            fine = _plain_score(value)
            before = [a for a in (*call.args, *[k.value for k in call.keywords if k is not kw])
                      if (a.end_lineno, a.end_col_offset) <= (value.lineno, value.col_offset)]
            if kw.arg != "score" or not fine or not before:
                continue
            last = max(before, key=lambda a: (a.end_lineno, a.end_col_offset))
            spans.append((starts[last.end_lineno - 1] + last.end_col_offset,
                          starts[value.end_lineno - 1] + value.end_col_offset))
    return _without_overlaps(spans)


def _hashed(data: bytes, name: str = "") -> bytes:
    """A check's bytes without what only reports a score, so adding a score doesn't void the rows already graded: the
    `score` argument of a `finish(` call and, in `passcheck.py` alone, the lines of `NOT_HASHED` and the `score`
    parameter of `finish`."""
    for start, end in sorted(_score_spans(data), reverse=True):
        data = data[:start] + data[end:]
    if name != "passcheck.py":
        return data
    kept = b"".join(line for line in data.splitlines(keepends=True) if line.rstrip() not in NOT_HASHED)
    return kept.replace(b", score: Optional[dict] = None", b"")


def check_hash(check: Path) -> str:
    """A hash of the code that decides a task: the check, any script beside it, the helper checks share, and
    `solution/` when one of those scripts names it, since a check that measures against it is decided by it too."""
    folder = Path(check).parent
    scripts = sorted(folder.glob("*.py"))
    files = {path.name: path for path in dict.fromkeys(scripts + [folder.parent / "passcheck.py"])}
    if any(b"solution" in path.read_bytes() for path in scripts) and (folder / "solution").is_dir():
        for path in _plugin_files(folder / "solution"):
            files[f"solution/{path.relative_to(folder / 'solution').as_posix()}"] = path
    digest = hashlib.sha256()
    for name, path in files.items():
        digest.update(name.encode() + b"\0" + (_hashed(path.read_bytes(), path.name) if path.is_file() else b"") + b"\0")
    return digest.hexdigest()[:16]


def _score(data: bytes) -> Optional[dict]:
    """The `{"found", "of", "stray"}` a check printed through `passcheck.finish(score=...)`, from its last score line;
    None when it printed none or the numbers don't hold together."""
    tag = "##score "
    lines = [line for line in data.decode("utf-8", "replace").splitlines() if line.startswith(tag)]
    try:
        score = json.loads(lines[-1][len(tag):]) if lines else None
    except ValueError:
        return None
    keys = ("found", "of", "stray")
    if not isinstance(score, dict) or set(score) != set(keys) or any(type(score[k]) is not int for k in keys):
        return None
    return score if 0 <= score["found"] <= score["of"] and score["stray"] >= 0 else None


def _last_line(data: bytes) -> str:
    lines = [line.strip() for line in data.decode("utf-8", "replace").splitlines() if line.strip()]
    return lines[-1][:300] if lines else ""


def _uncopyable(folder: str, names: list[str]) -> list[str]:
    """The entries a check couldn't read anyway (a socket, a pipe, a file or folder the run made unreadable), left out
        of the copy so they read as missing and fail the run instead of breaking the check."""
    out = []
    for name in names:
        path = os.path.join(folder, name)
        try:
            mode = os.lstat(path).st_mode
        except OSError:
            out.append(name)
            continue
        if stat.S_ISDIR(mode):
            readable = os.access(path, os.R_OK | os.X_OK)
        else:
            readable = stat.S_ISLNK(mode) or (stat.S_ISREG(mode) and os.access(path, os.R_OK))
        if not readable:
            out.append(name)
    return out


@functools.lru_cache(maxsize=None)
def _can_sandbox(tool: str) -> bool:
    """Whether `tool` can start a sandbox here: a host can bar it, as one that forbids unprivileged namespaces does."""
    probe = {"sandbox-exec": ["sandbox-exec", "-p", "(version 1)(allow default)", "true"],
             "bwrap": ["bwrap", "--ro-bind", "/", "/", "--unshare-net", "--die-with-parent", "--", "true"]}[tool]
    try:
        return shutil.which(tool) is not None and subprocess.run(probe, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def grade_sandbox(scratch: Path) -> tuple[list[str], str | None]:
    """The argv prefix that runs a check in the OS sandbox as a run's own commands are (no network, credential files
        unreadable, writes only under `scratch`), with its name, or ([], None) where neither sandbox-exec (macOS) nor
        bwrap (Linux) can start."""
    own = os.path.realpath(scratch)
    hidden = [os.path.realpath(os.path.expanduser(p)) for p in CREDENTIAL_FILES]
    if sys.platform == "darwin" and _can_sandbox("sandbox-exec"):
        def paths(items: list[str]) -> str:
            return " ".join(f"(subpath {json.dumps(p)})" for p in items)
        return ["sandbox-exec", "-p", f"(version 1)(allow default)(deny network*)(deny file-read* {paths(hidden)})"
                f"(deny file-write* (require-not (require-any {paths([own, '/dev'])})))"], "sandbox-exec"
    if sys.platform.startswith("linux") and _can_sandbox("bwrap"):
        masks = [arg for p in hidden if os.path.lexists(p)
                 for arg in (("--tmpfs", p) if os.path.isdir(p) else ("--ro-bind", "/dev/null", p))]
        return ["bwrap", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--bind", own, own, "--unshare-net",
                "--die-with-parent", *masks, "--"], "bwrap"
    return [], None


def path_limit(folder: Path) -> int:
    """The length in bytes a path under `folder` must stay below, from its nearest existing folder."""
    while not folder.exists() and folder.parent != folder:
        folder = folder.parent
    try:
        value = os.pathconf(folder, "PC_PATH_MAX")
    except (AttributeError, OSError, ValueError):
        value = -1
    return value if value > 0 else 260 if os.name == "nt" else 1024  # -1 is a limit the system leaves open


KEEP_DEPTH = 200  # folders below a run's own; copytree recurses per level, and Python stops near 1,000 frames


def keep_copy(source: Path, target: Path) -> Path | None:
    """`source` copied to `target` with every key blanked, or None. An entry whose path in the copy would be too long
    for the system, or more than KEEP_DEPTH folders down, is left out. A file the run left that is gone or unreadable by copy time drops this copy, not the
    batch; any other failure, such as a full disk or a keep folder that can't be written, stops it. A failed copy is
    removed, keys and all."""
    if not os.access(source, os.R_OK | os.X_OK):  # the ignore callback never sees the root, and the harness owns it
        os.chmod(source, stat.S_IRWXU)
    made, limit = not target.exists(), path_limit(target)
    # The system checks the path as given and again as its links resolve, so the longer of the two counts.
    roots = (os.fsencode(target), os.fsencode(os.path.realpath(target)))

    def ignore(folder: str, names: list[str]) -> list[str]:
        rel = os.path.relpath(folder, source)
        if rel != os.curdir and len(Path(rel).parts) >= KEEP_DEPTH:
            return names
        rel = b"" if rel == os.curdir else os.fsencode(rel) + os.fsencode(os.sep)
        room = limit - max(map(len, roots)) - len(rel) - 1  # the separator before the name
        return [*_uncopyable(folder, names), *(n for n in names if len(os.fsencode(n)) >= room)]

    try:
        shutil.copytree(source, target, symlinks=True, ignore=ignore)
        rowfile.redact_files(target)
        return target
    except shutil.Error as exc:
        if made:
            remove_tree(target)
        if all(not os.access(src, os.R_OK) for src, _, _ in exc.args[0]):
            return None
        raise
    except BaseException:
        if made:
            remove_tree(target)
        raise


def remove_tree(folder: Path) -> None:
    """`folder` removed even where a copy kept a folder read-only, as a Go module cache is."""
    def writable(func, path, _):
        os.chmod(os.path.dirname(path), stat.S_IRWXU)
        if os.path.isdir(path) and not os.path.islink(path):
            os.chmod(path, stat.S_IRWXU)
        func(path)

    shutil.rmtree(folder, **({"onexc": writable} if sys.version_info >= (3, 12) else {"onerror": writable}))


# Only stops a check that hangs. On an idle machine a grade takes about 22 s for a fast right answer and about 40 s for
# one near the task's limit, so 300 s stops a right answer only on a machine about 7 or more times slower.
GRADE_TIMEOUT = 300


def grade(check: Path, work: Path, answer: Path, timeout: int = GRADE_TIMEOUT) -> Grade:
    """The task's check run in the OS sandbox where one can start, on throwaway copies of the work dir and answer, with
        -I so code a run left can't shadow what the check imports."""
    digest = check_hash(check)
    scratch = Path(tempfile.mkdtemp(prefix="mrbench-grade-", dir=runs_folder()))
    jail, sandbox = grade_sandbox(scratch)
    try:
        copy = scratch / "work"
        if not os.access(work, os.R_OK | os.X_OK):  # the ignore callback never sees the root, and the harness owns it
            os.chmod(work, stat.S_IRWXU)
        shutil.copytree(work, copy, symlinks=True, ignore=_uncopyable)
        res = subprocess.run([*jail, sys.executable, "-I", "-c", _LAUNCH, str(check), str(copy), str(answer)],
                             capture_output=True, cwd=scratch,
                             env={**grading_env(dict(os.environ)), "TMPDIR": str(scratch)}, timeout=timeout)
    except subprocess.TimeoutExpired:  # code the run left that hangs the check fails the task, not the bench
        return Grade("fail", f"the check timed out after {timeout} s", digest, sandbox)
    except OSError as exc:
        return Grade("broken", f"the work dir could not be copied for the check: {exc}", digest, sandbox)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    score = _score(res.stdout)
    if res.returncode == 0:
        return Grade("pass", _last_line(res.stdout), digest, sandbox, score)
    if res.returncode == 2:
        return Grade("broken", _last_line(res.stderr) or _last_line(res.stdout), digest, sandbox)
    return Grade("fail", _last_line(res.stdout) or f"the check exited {res.returncode}", digest, sandbox, score)


def can_start(spent: float, budget: float, max_total: float) -> bool:
    # A run can pass --max-budget-usd by one response plus what running subagents spend before they stop, so
    # this leaves room for twice its cap. That is a margin, not a bound.
    return spent + 2 * budget <= max_total


def plugin_data_dir(env: dict) -> Path:
    """Where Claude Code keeps the --plugin-dir router's data (health, the ledger):
    <config>/plugins/data/<id>, the id with anything but letters, digits, _ and - turned into -."""
    return Path(env["CLAUDE_CONFIG_DIR"]) / "plugins" / "data" / re.sub(r"[^A-Za-z0-9_-]", "-", f"{_plugin_name()}@inline")


def session_dir(env: dict) -> Path:
    """The run's transcripts: <config>/projects/<CLAUDE_CODE_PROJECT_DIR_NAME> (https://code.claude.com/docs/en/env-vars)."""
    return Path(env["CLAUDE_CONFIG_DIR"]) / "projects" / env["CLAUDE_CODE_PROJECT_DIR_NAME"]


def read_stream(stdout: str) -> tuple[dict, dict, dict[str, int], list[dict], list[dict]]:
    """The init event, the last result line, the subagents started by type, each Agent call and each Workflow call in
        order, skipping a line that isn't a JSON object and a tool_use id seen before."""
    init, result, started, calls, workflows = {}, {}, {}, {}, {}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "system" and event.get("subtype") == "init" and not init:
            init = event
        elif event.get("type") == "result":
            result = event
        elif event.get("type") == "assistant":
            message = event.get("message") if isinstance(event.get("message"), dict) else {}
            parent = event.get("parent_tool_use_id")
            mine = calls.get(parent) if isinstance(parent, str) else None
            if mine and mine["ran_on"] is None and isinstance(message.get("model"), str):
                mine["ran_on"] = message["model"]
            for block in message.get("content") or []:
                if (isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Workflow"
                        and block.get("id") not in workflows):
                    named = (block.get("input") if isinstance(block.get("input"), dict) else {}).get("name")
                    workflows[block.get("id")] = {
                        "name": None if named is None else named if isinstance(named, str) and AGENT_NAME.fullmatch(named)
                        else "invalid", "is_error": None}
                if (isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in ("Agent", "Task")
                        and block.get("id") not in calls):
                    call = block.get("input") if isinstance(block.get("input"), dict) else {}
                    kind = call.get("subagent_type") or "general-purpose"
                    if not isinstance(kind, str) or not AGENT_NAME.fullmatch(kind):
                        kind = "invalid"
                    started[kind] = started.get(kind, 0) + 1
                    calls[block.get("id")] = {"agent": kind, "named_model": call.get("model") or None,
                                              "named_effort": call.get("effort") or None, "ran_on": None}
        elif event.get("type") == "user":
            # What a workflow's result holds isn't documented, so only the block's own error flag is read.
            message = event.get("message") if isinstance(event.get("message"), dict) else {}
            content = message.get("content") if isinstance(message.get("content"), list) else []
            for block in content:
                mine = workflows.get(block.get("tool_use_id")) if isinstance(block, dict) else None
                if mine and block.get("type") == "tool_result":
                    mine["is_error"] = block.get("is_error") is True
    return init, result, started, list(calls.values()), list(workflows.values())


def plugin_loaded(init: dict) -> bool:
    """Whether system/init lists the router among the loaded plugins and reports no plugin errors."""
    name = _plugin_name()
    listed = any(isinstance(p, dict) and str(p.get("name", "")).split("@")[0] == name for p in init.get("plugins") or [])
    return listed and not init.get("plugin_errors")


PRICES = json.loads((BENCH / "prices.json").read_text(encoding="utf-8"))


def price(model_id: str) -> dict | None:
    """List prices for a full model ID, or None for a version the table doesn't list, since a near match never counts:
        a new version is often priced differently."""
    model_id = re.sub(r"-\d{8}$", "", (model_id or "").lower().split("[")[0])
    if model_id in PRICES:
        return PRICES[model_id]
    families = [k for k in PRICES if k.endswith("-*") and model_id.startswith(k[:-1])]
    return PRICES[max(families, key=len)] if families else None


def list_cost(model_id: str, tokens: dict) -> float | None:
    """USD for one request's tokens at list price, or None for a model with no price."""
    rates = price(model_id)
    if not rates:
        return None
    prompt = (tokens.get("input_tokens", 0) + tokens.get("cache_read_input_tokens", 0)
              + tokens.get("cache_creation_input_tokens", 0))
    if "over_100k" in rates and prompt > 100000:
        rates = rates["over_100k"]
    # The rest of the writes count as five minutes.
    hour = max(0, min(tokens.get("ephemeral_1h_input_tokens", 0), tokens.get("cache_creation_input_tokens", 0)))
    total = (tokens.get("input_tokens", 0) * rates.get("input", 0)
             + tokens.get("output_tokens", 0) * rates.get("output", 0)
             + tokens.get("cache_read_input_tokens", 0) * rates.get("cache_read", 0)
             + (tokens.get("cache_creation_input_tokens", 0) - hour) * rates.get("cache_write", 0)
             + hour * rates.get("cache_write_1h", 2 * rates.get("input", 0)))
    return round(total / 1_000_000, 6)


def _message_usd(message: dict) -> float | None:
    """One transcript message's list-price cost, the five-minute and one-hour cache writes priced apart; None for a
    model with no price, and 0 for a message with no tokens, like an error notice."""
    usage = message["usage"]
    tokens = {k: v for k, v in usage.items() if isinstance(v, (int, float))}
    tokens.update({k: v for k, v in (usage.get("cache_creation") or {}).items() if isinstance(v, (int, float))})
    cost = list_cost(message.get("model") or "", tokens)
    return 0.0 if cost is None and not any(tokens.values()) else cost


def _transcript_messages(path: Path) -> dict[str, dict]:
    """The priced messages of one transcript by id; streamed lines repeat a message's usage, so the last line wins."""
    messages = {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return messages
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        message = event.get("message") if isinstance(event, dict) else None
        if isinstance(message, dict) and isinstance(message.get("usage"), dict) and message.get("id"):
            messages[message["id"]] = message
    return messages


def transcript_cost(folder: Path) -> float | None:
    """A run's spend at list price from its saved transcripts, main and subagents, each message once (streamed lines
    repeat its usage, and a message in two transcripts counts once); None when no transcript holds usage or a
    message's model has no price, so the budget stands in rather than an understated sum."""
    spend = transcript_spend(folder)
    return None if spend is None else round(spend["main"] + sum(spend["agents"].values()) - spend["overlap"], 6)


def transcript_spend(folder: Path) -> dict | None:
    """A run's list-price spend with each transcript priced in full on its own: `main` for the main loop's, and `agents`
    by subagent id, from <session>/subagents/agent-<id>.jsonl. `overlap` is the price of messages found in more than
    one transcript, which the parts count again, so it shows in the gap to the run's total. None when no transcript
    holds usage or a message's model has no price."""
    if not folder.is_dir():
        return None
    seen: dict[str, float] = {}
    main, overlap, agents = 0.0, 0.0, {}
    for path in sorted(folder.rglob("*.jsonl")):
        sub = path.parent.name == "subagents" and path.name.startswith("agent-")
        total = 0.0
        for mid, message in _transcript_messages(path).items():
            cost = _message_usd(message)
            if cost is None:
                return None
            total += cost
            if mid in seen:
                overlap += cost
            seen[mid] = cost
        if sub:
            key = path.name[len("agent-"):-len(".jsonl")]
            agents[key] = agents.get(key, 0.0) + total
        else:
            main += total
    if not seen:
        return None
    return {"main": main, "agents": {k: round(v, 6) for k, v in agents.items()}, "overlap": round(overlap, 6)}


def _stamped(path: Path) -> list[tuple[float, dict]]:
    """A transcript's entries that carry a timestamp, in file order, as (seconds since the epoch, entry)."""
    out = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            entry = json.loads(line)
            out.append((datetime.datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp(), entry))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return out


def _blocks(entry: dict) -> list[dict]:
    content = entry.get("message", {}).get("content") if isinstance(entry.get("message"), dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _said(entry: dict) -> str:
    content = entry.get("message", {}).get("content") if isinstance(entry.get("message"), dict) else None
    return content if isinstance(content, str) else " ".join(
        str(b.get("text", "")) for b in _blocks(entry) if b.get("type") == "text")


def _turn_ended(entries: list[tuple[float, dict]], before: float) -> bool:
    """Whether the last message before `before` is the model's, with every tool call before then answered."""
    last, asked, answered = None, set(), set()
    for when, entry in entries:
        if when < before and entry.get("type") in ("user", "assistant"):
            last = entry["type"]
            asked |= {b.get("id") for b in _blocks(entry) if b.get("type") == "tool_use"}
            answered |= {b.get("tool_use_id") for b in _blocks(entry) if b.get("type") == "tool_result"}
    return last in (None, "assistant") and asked <= answered


def wakeups(folder: Path, ended: float | None = None) -> dict:
    """A run's `ScheduleWakeup` facts from its transcripts, each None when `folder` holds no session transcript.
    `wakeups_set` counts the calls that set one and `wakeups_cancelled` the ones it stopped before they fired.
    `wakeup_wait_ms` is how long it sat idle on one, since a headless session doesn't exit while one is pending: for
    each wakeup that fired, the time since the last entry any transcript wrote before it. With `ended`, the run's end
    in seconds since the epoch, a wakeup still pending then counts the time from that last entry to the end. Counted
    only when the session and every subagent had ended their turn."""
    mains = sorted(folder.glob("*.jsonl")) if folder.is_dir() else []
    if not mains:
        return {"wakeup_wait_ms": None, "wakeups_set": None, "wakeups_cancelled": None}
    total, made, cancelled = 0.0, 0, 0
    for main in mains:
        entries, prompts, pending = _stamped(main), set(), False
        subs = [_stamped(p) for p in sorted(main.with_suffix("").rglob("*.jsonl"))]
        # Claude Code marks the prompt a wakeup delivers; an older transcript is matched by the prompt's text.
        marked = any("wakeupSource" in e for _, e in entries)

        def idle(until: float) -> float:
            # A queued prompt is stamped when the wakeup fires, so it is no sign of work.
            quiet = [w for w, e in entries if w < until and e.get("type") != "queue-operation"]
            quiet += [w for other in subs for w, _ in other if w < until]
            return until - max(quiet) if quiet and all(_turn_ended(t, until) for t in [entries, *subs]) else 0

        for when, entry in entries:
            if entry.get("type") == "assistant":
                for b in _blocks(entry):
                    given = b.get("input") if b.get("type") == "tool_use" and b.get("name") == "ScheduleWakeup" else None
                    if isinstance(given, dict) and given.get("stop") is True:
                        cancelled += 1 if pending else 0
                        pending = False
                    elif isinstance(given, dict) and isinstance(given.get("prompt"), str):
                        prompts.add(given["prompt"].strip())
                        made += 1
                        pending = True
            elif entry.get("type") == "user" and (bool(entry.get("wakeupSource")) if marked
                                                  else _said(entry).strip() in prompts - {""}):
                total += idle(when)
                pending = False
        if pending and ended is not None:
            total += idle(ended)
    return {"wakeup_wait_ms": round(total * 1000), "wakeups_set": made, "wakeups_cancelled": cancelled}


def ledger_rows(env: dict) -> list[dict] | None:
    """The router's ledger rows for a run, in order, skipping lines that aren't objects; None when it kept no ledger or
        the file can't be read."""
    path = plugin_data_dir(env) / "ledger.jsonl"
    if not path.is_file():
        return None
    try:
        path.read_text(encoding="utf-8")  # read_ledger gives [] for an unreadable file and reads past bad bytes
    except (OSError, ValueError):
        return None
    return read_ledger(path=path)


def agent_types(env: dict) -> dict[str, str]:
    """Each subagent's type by id, from the saved session's subagents/agent-<id>.meta.json (a layout no page documents;
        Claude Code 2.1.330 writes it), read by the ledger spend join and the `router_silent` check."""
    types = {}
    for meta in session_dir(env).glob("*/subagents/agent-*.meta.json"):
        try:
            types[meta.name[len("agent-"):-len(".meta.json")]] = json.loads(meta.read_text(encoding="utf-8"))["agentType"]
        except (OSError, ValueError, KeyError):
            continue
    return types


def spend_by_agent(ledger: list[dict] | None, types: dict[str, str], total: object,
                   priced: dict | None = None) -> dict[str, float]:
    """A run's spend by agent type: each subagent priced from its own transcript (`priced`, from `transcript_spend`),
        else from the router's newest usage row for it, which holds all its turns and names its type, else the
        transcripts do. `main` is the main transcript's own price when `priced` has it, else the rest of the run's
        total (clamped at 0), else absent when the total is unknown. The run's total stays as Claude Code reports it;
        `cost_gap` says how far the parts are from it."""
    last: dict[str, tuple[float, object]] = {}
    for row in ledger or []:
        if row.get("event") == "usage" and row.get("agent_id") and isinstance(row.get("cost_usd"), (int, float)):
            last[row["agent_id"]] = (row["cost_usd"], row.get("agent"))
    for agent_id, usd in ((priced or {}).get("agents") or {}).items():
        last[agent_id] = (usd, last.get(agent_id, (0.0, None))[1])
    spend: dict = {}
    for agent_id, (usd, agent) in last.items():
        who = agent if isinstance(agent, str) and agent else types.get(agent_id, "unknown")
        spend[who] = round(spend.get(who, 0.0) + usd, 6)
    if priced:
        spend["main"] = round(priced["main"], 6)
    elif isinstance(total, (int, float)):
        spend["main"] = round(max(0.0, total - sum(usd for usd, _ in last.values())), 6)
    return spend


def cost_gap(spend: dict | None, total: object) -> float | None:
    """The run's total minus the sum of its priced parts; negative when the parts add up to more than the total. None
    when either is unknown."""
    if not spend or "main" not in spend or not isinstance(total, (int, float)) or isinstance(total, bool):
        return None
    return round(total - sum(spend.values()), 6)


ROUTED_KEYS = ("agent", "kind", "level", "model", "effort", "source", "escalated_from", "on_record")  # on_record only when false


def spawns(ledger: list[dict]) -> list[dict]:
    """A router run's spawn decisions, in order, leaving out a key the router didn't log so an older router's missing
        escalated_from reads as unknown rather than as no escalation."""
    return [{k: row[k] for k in ROUTED_KEYS if k in row} for row in ledger if row.get("event") == "spawn"]


def _text(value) -> str:
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")


def _git_head() -> str | None:
    res = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return res.stdout.strip() or None


def _git_dirty() -> bool:
    """Whether bench/ or the plugin has changes HEAD doesn't hold, so bench_commit isn't the code that ran; the bench's
        own output under bench/results/ isn't code, so a results file written earlier in a run doesn't count."""
    res = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "bench", "plugins",
                          ":(exclude)bench/results"], capture_output=True, text=True)
    return bool(res.stdout.strip())


FINAL_FILE_CHARS = 20_000  # kept per file
FINAL_ROW_CHARS = 80_000  # kept per row, the reply and every file together


def final_answer(shipped: Path, work: Path, reply: str) -> dict:
    """What the check graded, kept in the row because the work dir is deleted after the run: the full reply (alone cut
        to the row cap), each text file the run added or changed against the task's repo/, the files it removed, and the
        names of files left out (binary, unreadable, a link out of the work dir, caches, or over the caps)."""
    reply = reply[:FINAL_ROW_CHARS]
    room, files, omitted, root = FINAL_ROW_CHARS - len(reply), {}, [], work.resolve()
    for path in sorted(p for p in work.rglob("*") if p.is_file()):
        rel = path.relative_to(work).as_posix()
        if "__pycache__" in path.parts or rel.startswith((".claude/", ".pytest_cache/")) or path.suffix == ".pyc":
            continue
        before = shipped / rel
        try:  # the money for the run is spent by now, so a file that can't be read must not lose the row
            if root not in path.resolve().parents:
                omitted.append(rel)
                continue
            # A UTF-8 character is at most 4 bytes, so a bigger file can't fit the cap; reading it could exhaust memory.
            if path.stat().st_size > 4 * FINAL_FILE_CHARS:
                if not (before.is_file() and filecmp.cmp(before, path, shallow=False)):
                    omitted.append(rel)
                continue
            data = path.read_bytes()
        except OSError:
            omitted.append(rel)
            continue
        if before.is_file() and before.read_bytes() == data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            omitted.append(rel)
            continue
        if len(text) > FINAL_FILE_CHARS or len(text) > room:
            omitted.append(rel)
            continue
        files[rel], room = text, room - len(text)
    removed = sorted(p.relative_to(shipped).as_posix() for p in shipped.rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts and not (work / p.relative_to(shipped)).exists())
    return {"reply": reply, "files": files, "removed": removed, "omitted": omitted}


def runs_folder() -> Path:
    """RUNS, made private to this user; on a shared /tmp another user could have made it first."""
    RUNS.mkdir(mode=0o700, exist_ok=True)
    if hasattr(os, "getuid") and RUNS.stat().st_uid != os.getuid():
        raise RuntimeError(f"{RUNS} belongs to another user")
    return RUNS


GRACE = 5  # seconds the session's processes get to exit on SIGTERM before SIGKILL


def end_session(proc: subprocess.Popen) -> None:
    """Ends every process the session started, which outlive claude when it is killed and can outlive it when it exits:
        on POSIX its process group gets SIGTERM, then SIGKILL if a member still runs GRACE seconds later. On Windows
        `taskkill` ends claude's tree at once, and finds nothing once claude has exited."""
    if os.name == "nt":
        if proc.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            proc.kill()
        return
    deadline = time.monotonic() + GRACE
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        ended = False
        while not ended and time.monotonic() < deadline:
            proc.poll()  # claude unwaited for stays in the group as a zombie
            time.sleep(0.05)
            ended = not _group_exists(proc.pid)
        if not ended:  # straight after the check: an emptied group's id could be reused by then
            os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:  # the group is empty
        pass
    except PermissionError:  # a group we may not signal is not ours to end
        pass
    except BaseException:  # an interrupt still ends the group, then propagates
        _sigkill_group(proc.pid)
        raise


def _group_exists(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    return True


def _sigkill_group(pgid: int) -> None:
    try:
        if _group_exists(pgid):
            os.killpg(pgid, signal.SIGKILL)
    except OSError:  # not ours to signal
        pass


def run_claude(cmd: list[str], work: Path, env: dict, timeout: float, timing: dict) -> tuple[str, str, int]:
    """claude's output and exit code, run in a process group of its own that is ended however the run ends; a timeout
        raises with the output read by then. timing["ended"] is when claude's wait ends, before its group is ended."""
    proc = subprocess.Popen(cmd, cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True, creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    try:
        out, err = proc.communicate(timeout=timeout)
    except BaseException as exc:
        timing["ended"] = time.monotonic()
        end_session(proc)
        if os.name == "nt" and isinstance(exc, subprocess.TimeoutExpired):  # Windows keeps what it read from the timeout
            exc.stdout, exc.stderr = proc.communicate()
        else:
            proc.wait()  # the timeout already holds the output read so far
        raise
    timing["ended"] = time.monotonic()
    end_session(proc)  # a background job the session started can outlive it
    return out, err, proc.returncode


def run_quality(task: dict, work: Path, final: dict, graded: "Grade", stopped_by: str | None) -> dict:
    """What a run left beyond pass or fail (`bench/quality.py`); a failure here costs the row nothing and is kept in
    `quality_error`."""
    out = {"diff_stats": None, "tests_broken": None, "visible_pass": None, "silent_wrong": None, "quality_error": None}
    tmp = None
    try:
        names = task["dir"] / "scope.txt"
        scope = [g.strip() for g in names.read_text(encoding="utf-8").splitlines() if g.strip() and not g.startswith("#")] \
            if names.is_file() else None
        out["diff_stats"] = quality.diff_stats(task["dir"] / "repo", final, scope, work)
        if stopped_by is None and graded.verdict in ("pass", "fail"):
            tmp = Path(tempfile.mkdtemp(prefix="mrbench-tests-", dir=runs_folder()))
            jail, _ = grade_sandbox(tmp)
            found = quality.test_outcomes(task["dir"] / "repo", work, task["brief"], tmp, jail,
                                          {**grading_env(dict(os.environ)), "TMPDIR": str(tmp)})
            if found:
                out.update(found)
                if found["visible_pass"] is not None:
                    out["silent_wrong"] = not graded.passed and found["visible_pass"]
    except Exception as exc:
        out["quality_error"] = f"{type(exc).__name__}: {exc}"[:300]
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    return out


def run_one(task: dict, config: dict, options: dict) -> dict:
    # No task or configuration name: a brief that quotes its working directory would tell the model what it is graded on.
    scratch = Path(tempfile.mkdtemp(dir=runs_folder()))
    work = scratch / "work"
    try:
        shutil.copytree(task["dir"] / "repo", work)
        cmd, env = command(prompt(task, config), config,
                           {**options, "config_dir": str(scratch / "config"), "scratch": str(scratch)}, dict(os.environ),
                           task.get("shape", "single"))
    except BaseException:
        shutil.rmtree(scratch, ignore_errors=True)
        raise
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    clock, began, timing = time.monotonic(), time.time(), {}
    stdout, stderr, code, wall_ms, result, init, started_agents, calls = "", "interrupted", None, None, {}, {}, {}, []
    workflows: list[dict] = []
    ledger, types, final, graded, kept, stopped, priced, transcripts = None, {}, None, None, None, None, None, None
    spent, extras, woken = None, {}, {}
    stopped_by = None
    # Once claude starts the run costs money, so whatever stops it (a timeout, an interrupt or SIGTERM), the row is still built
    # and the scratch removed; with no result it is priced from its transcripts, or charged the whole budget.
    try:
        try:
            stdout, stderr, code = run_claude(cmd, work, env, options["timeout"], timing)
        except subprocess.TimeoutExpired as exc:
            stdout, stderr, code, stopped_by = _text(exc.stdout), "timed out", None, "timeout"
        init, result, started_agents, calls, workflows = read_stream(stdout)
        if result.get("subtype") == BUDGET_STOP:
            stopped_by = "budget"
        answer = result.get("result") or ""
        (scratch / "answer.txt").write_text(answer, encoding="utf-8")
        if not isinstance(result.get("total_cost_usd"), (int, float)) or result.get("subtype") == "error_during_execution":
            priced = transcript_cost(session_dir(env))
        # Read before grading: the check also runs the code the run left, which could rewrite these files.
        ledger = ledger_rows(env) if config.get("plugin") else None
        types = agent_types(env)
        spent = transcript_spend(session_dir(env))
        woken = wakeups(session_dir(env), began + timing.get("ended", time.monotonic()) - clock)
        final = final_answer(task["dir"] / "repo", work, answer)
        # A run the harness cut short isn't solved, whatever it had written by then.
        graded = (Grade("fail", f"the harness stopped the run ({stopped_by}), so it isn't solved",
                        check_hash(task["dir"] / "check.py")) if stopped_by
                  else grade(task["dir"] / "check.py", work, scratch / "answer.txt"))
        extras = run_quality(task, work, final, graded, stopped_by)
        denied = bool(result.get("permission_denials"))
        if options.get("transcripts") and (not graded.passed or denied) and session_dir(env).is_dir():
            transcripts = keep_copy(session_dir(env), Path(options["transcripts"]) / scratch.name)
        if options.get("keep"):  # the run's config folder, transcripts and all, is inside its scratch folder
            kept = keep_copy(scratch, Path(options["keep"]) / scratch.name)
    except BaseException as exc:
        stopped = exc
        if isinstance(exc, Terminated):
            stopped_by = "signal"
        if priced is None:
            priced = transcript_cost(session_dir(env))
    # The run's wall time: Claude Code's own duration_ms can fall short of it. Not counted: the group's teardown.
    wall_ms = round((timing.get("ended", time.monotonic()) - clock) * 1000)
    shutil.rmtree(scratch, ignore_errors=True)
    if graded is None:
        graded = Grade("stopped", f"the bench stopped before the check finished: {stopped!r}",
                       check_hash(task["dir"] / "check.py"))
    row = record(task, config, options, result,
                 {"started_at": started, "wall_ms": wall_ms, "exit_code": code, "stderr": stderr, "stopped_by": stopped_by,
                  "grade": graded._asdict(), "final_answer": final,
                  "ledger": ledger, "agent_types": types, "transcript_spend": spent, "quality": extras,
                  "kept": kept and str(kept), "init": init, "agents_started": started_agents,
                  "agent_calls": calls, "workflow_calls": workflows,
                  "agent_overrides": sum(bool(c["named_model"] or c["named_effort"]) for c in calls),
                  "transcript_cost": priced, "transcripts": transcripts and str(transcripts),
                  **woken})
    if stopped is not None:
        stopped.row = row  # main writes it before the bench stops
        raise stopped
    return row


WARM_PROMPT = "Reply with the word ok."
WARM_BUDGET = 0.25  # --max-budget-usd for a warm-up, or --budget when that is lower
WARM_TIMEOUT = 300  # seconds before a warm-up is killed, or --timeout when that is shorter


def warm_up(config: dict, options: dict) -> tuple[float, str | None, str | None]:
    """One session of the arm's own flags, plugin copy and settings, on a prompt that needs no tool, so the arm's first
    recorded run finds the shared prompt prefix cached. Returns its cost, why it failed or None, and the refusal reason
    a real run would get."""
    scratch = Path(tempfile.mkdtemp(dir=runs_folder()))
    budget = min(WARM_BUDGET, options["budget"])

    def priced() -> float:
        cost = transcript_cost(session_dir(env))
        return budget if cost is None else cost
    try:
        (scratch / "work").mkdir()
        cmd, env = command(WARM_PROMPT, config, {**options, "budget": budget, "config_dir": str(scratch / "config"),
                                                 "scratch": str(scratch)}, dict(os.environ))
        try:
            stdout, stderr, code = run_claude(cmd, scratch / "work", env, min(WARM_TIMEOUT, options["timeout"]), {})
        except subprocess.TimeoutExpired:
            return priced(), "timed out", None
        except BaseException as exc:
            exc.cost = priced()  # paid for, so main still records it
            raise
        result = read_stream(stdout)[1]
        cost = result.get("total_cost_usd")
        if not isinstance(cost, (int, float)):
            cost = priced()
        if code != 0 or result.get("is_error") or result.get("subtype") != "success":
            said = (str(result.get("result") or "") or stderr).strip()[-200:]
            return cost, f"exit {code}, {result.get('subtype') or 'no result'}: {said}", refusal(
                {**result, "exit_code": code, "answer": result.get("result"), "stderr": stderr, "total_cost_usd": cost})
        return cost, None, None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _denial(d: dict) -> dict:
    tool_input = d.get("tool_input")
    text = tool_input.get("command") if isinstance(tool_input, dict) and isinstance(tool_input.get("command"), str) \
        else json.dumps(tool_input, sort_keys=True)
    return {"tool": d.get("tool_name"), "input": text[:200]}


def never_started(init: dict, result: dict, exited: bool) -> bool:
    """Whether Claude Code stopped before the session began, from a startup failure reason or an error result with no
        turns, no API status and no init event."""
    if result.get("startup_failure_reason"):
        return True
    return exited and not init and (not result or (result.get("subtype") == "error_during_execution"
                                                   and result.get("num_turns") == 0
                                                   and result.get("api_error_status") is None))


def arm_settings(config: dict, model: str, timeout: int | None, budget: float) -> dict:
    """What a configuration sets on a run, as its row records it: `plugin` is whether it loads the plugin and
    `env_hash` a short hash of its `env`."""
    env = json.dumps(config.get("env") or {}, sort_keys=True).encode()
    return {"main_model": config.get("model", model), "session_effort": config.get("effort"),
            "prompt": config.get("prompt", "delegate"), "timeout": timeout, "budget_usd": budget,
            "plugin": bool(config.get("plugin")), "env_hash": hashlib.sha256(env).hexdigest()[:8]}


def prompt_shape(config: dict, task: dict) -> str:
    """The wording a run's session got: `plain` for the brief alone, else the task's shape, `coordinate` by default."""
    return "plain" if config.get("prompt") == "plain" else task.get("shape", "coordinate")


def row_shape(row: dict) -> str:
    """A row's `prompt_shape`; a row without one (the one-subagent prompt) is its own value, `none`."""
    return row.get("prompt_shape") or "none"


def settings_mismatch(rows: list[dict], configs: dict[str, dict], tasks: dict[str, dict], model: str,
                      timeout: int | None, budget: float) -> list[tuple[str, str, str, str]]:
    """Each (configuration, field, on record, now) where a row's settings differ from what its configuration would run
    with: the arm's own fields, and `prompt_shape` per task, where a row without one (the one-subagent prompt) is `none`."""
    found = {(r["config"], field, str(had), str(want)) for r in rows
             for field, had in row_settings(r).items()
             if had != (want := arm_settings(configs[r["config"]], model, timeout, budget)[field])}
    found |= {(r["config"], f"prompt_shape on `{r['task']}`", row_shape(r), want) for r in rows
              if r.get("task") in tasks and row_shape(r) != (want := prompt_shape(configs[r["config"]], tasks[r["task"]]))}
    return sorted(found)


def row_settings(row: dict) -> dict:
    """The same fields read from a row; `prompt` from an older harness reads as the setting it had then, and a
    `timeout`, `budget_usd`, `plugin` or `env_hash` it didn't write is left out, so it matches."""
    return {"main_model": row.get("main_model"), "session_effort": row.get("session_effort"),
            "prompt": row.get("prompt", "delegate"), **{k: row[k] for k in ("timeout", "budget_usd", "plugin", "env_hash") if k in row}}


def record(task: dict, config: dict, options: dict, result: dict, facts: dict) -> dict:
    """The row for one run, from Claude Code's result line and what the runner saw around the process."""
    models = {name: {k: usage.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens",
                                                "cacheCreationInputTokens", "costUSD", "costBasis")}
              for name, usage in (result.get("modelUsage") or {}).items()}
    # modelUsage counts subagents and workflow agents too; result.usage counts only the main loop.
    usage = result.get("modelUsage")
    cache = {field: sum(u.get(key) or 0 for u in usage.values() if isinstance(u, dict)) if isinstance(usage, dict) else None
             for field, key in (("cache_read_tokens", "cacheReadInputTokens"),
                                ("cache_write_tokens", "cacheCreationInputTokens"), ("fresh_input_tokens", "inputTokens"))}
    cost = result.get("total_cost_usd")
    ledger, code = facts["ledger"], facts["exit_code"]
    stderr = facts["stderr"][-300:] if code else ""
    unstarted = never_started(facts.get("init") or {}, result, code is not None)
    if unstarted:
        cost = 0  # the start never reached the API
    refused = refusal({"is_error": result.get("is_error"), "exit_code": code, "stderr": stderr,
                       "api_error_status": result.get("api_error_status"), "answer": result.get("result"),
                       "subtype": result.get("subtype"), "total_cost_usd": cost, "num_turns": result.get("num_turns")})
    # A cost of 0 on error_during_execution "may be zeroed" (https://code.claude.com/docs/en/agent-sdk/cost-tracking.md), except when a
    # limit, the network or a rejected request stopped the run or it never started; an account error can come part-way.
    known = unstarted or isinstance(cost, (int, float)) and not (
        result.get("subtype") == "error_during_execution" and cost == 0 and refused not in ("limit", "network", "api_rejected"))
    priced = facts.get("transcript_cost")
    source = "result" if known else "transcripts" if priced is not None else "budget"
    started, overrides = facts.get("agents_started") or {}, facts.get("agent_overrides") or 0
    # Which credential paid: with both ANTHROPIC_API_KEY and CLAUDE_CODE_OAUTH_TOKEN set, the key does.
    auth = (facts.get("init") or {}).get("apiKeySource")
    costs = None if ledger is None and not facts.get("transcript_spend") \
        else spend_by_agent(ledger, facts["agent_types"], cost if known else None, facts.get("transcript_spend"))
    return {
        "schema": ROW_SCHEMA, "task": task["id"], "task_revision": task.get("revision", 1), "class": task["class"],
        "shape": task.get("shape", "single"), "config": config["id"],
        "prompt_shape": prompt_shape(config, task),
        "batch": options.get("batch"), "order_seed": options.get("seed"),
        "started_at": facts["started_at"], "claude_version": options["claude_version"],
        **arm_settings(config, options["model"], options.get("timeout"), options["budget"]),
        "auth": auth if isinstance(auth, str) else None,
        "bench_commit": options["commit"], "bench_dirty": options.get("dirty"),
        "plugin_hash": frozen_copy(config, options)[1] if config.get("plugin") else None,
        "plugin_version": plugin_version(frozen_copy(config, options)[0]) if config.get("plugin") else None,
        "managed_settings": options.get("managed"),
        "claude_started": not unstarted, "startup_failure_reason": result.get("startup_failure_reason"),
        # With no init event the stream never began, so it can't say whether the plugin loaded.
        "plugin_loaded": (plugin_loaded(facts["init"]) if facts.get("init") else None) if config.get("plugin") else None,
        "agent_costs": costs,
        "agent_cost_gap_usd": cost_gap(costs, cost if known else None),
        **(facts.get("quality") or {}),
        "routed": None if ledger is None else spawns(ledger),
        # The router leaves a fork on the session's model, so a fork is no call it should have routed.
        "router_silent": bool(config.get("plugin"))
        and (any(c.get("ran_on") and c.get("agent") != "fork" for c in facts.get("agent_calls") or [])
             or any(kind != "fork" for kind in (facts.get("agent_types") or {}).values()))
        and not any(r.get("event") == "spawn" for r in ledger or []),
        "gate_events": sum(r.get("event") == "gate" for r in ledger or []),
        "exit_code": code, "stopped_by": facts.get("stopped_by"), "subtype": result.get("subtype"),
        "is_error": result.get("is_error"),
        "api_error_status": result.get("api_error_status"), "terminal_reason": result.get("terminal_reason"),
        "errors": result.get("errors"),
        # Without a cost from the result, the transcripts' list price, else the whole budget so totals never understate.
        "total_cost_usd": cost if known else priced if priced is not None else options["budget"],
        "cost_known": known, "cost_source": source,
        "duration_ms": result.get("duration_ms"), "duration_api_ms": result.get("duration_api_ms"),
        "wall_ms": facts["wall_ms"], "wakeup_wait_ms": facts.get("wakeup_wait_ms"),
        "wakeups_set": facts.get("wakeups_set"), "wakeups_cancelled": facts.get("wakeups_cancelled"),
        "num_turns": result.get("num_turns"),
        "models": models, "prices": {name: price(name) for name in models}, **cache,
        "agents_started": started, "agent_calls": facts.get("agent_calls") or [], "agent_overrides": overrides,
        "workflow_calls": facts.get("workflow_calls") or [],
        "permission_denials": [_denial(d) for d in result.get("permission_denials") or [] if isinstance(d, dict)],
        "passed": facts["grade"]["verdict"] == "pass", "grade": facts["grade"],
        "answer": (result.get("result") or "")[:2000], "final_answer": facts["final_answer"],
        **({"kept": facts["kept"]} if facts["kept"] else {}),
        **({"transcripts": facts["transcripts"]} if facts.get("transcripts") else {}),
        "stderr": stderr,
    }


def schedule(tasks: list[dict], configs: list[dict], runs: int, first_run: int = 0,
             seed: int = 0) -> list[tuple[int, dict, dict]]:
    """Each run to make as (run number, task, configuration), in an order shuffled by `seed`, so no
    configuration always goes first on a cold prompt cache or at one time of day."""
    out = [(run_index, task, config) for run_index in range(first_run, first_run + runs)
           for task in tasks for config in configs]
    random.Random(seed).shuffle(out)
    return out


def set_aside(row: dict) -> str | None:
    """Why a row stays out of the results: claude stopped before the session began (so no API call was made), the
    API never got to the task, a router run's plugin didn't load, or its router logged nothing for a subagent that
    ran."""
    return (("no_start" if row.get("claude_started") is False else None) or refusal(row)
            or ("plugin_not_loaded" if row.get("plugin_loaded") is False else None)
            or ("router_silent" if row.get("router_silent") else None))


# Set-aside reasons that count toward one arm's own stop, whatever the other arms do between them.
ARM_STOP = ("api_rejected", "plugin_not_loaded", "router_silent")
# Set-aside reasons a pause can't fix; this many in a row stop the bench.
NO_RETRY = {"api_error": "the API refused the account", "api_rejected": "the API rejected the request", "no_start": "claude stopped before the session began",
            "plugin_not_loaded": "the plugin did not load",
            "router_silent": "the router logged no spawn though a subagent ran"}


def retried(reason: str | None) -> str:
    """What a set-aside reason a pause can fix covers, as the messages of a retry say it."""
    return ("a network failure" if reason == "network"
            else "a rate, session or weekly limit, an overload or another error that clears on a retry")


def _finite_above_zero(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"must be a finite number above zero, not {text!r}")
    return value


def _whole_above_zero(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be a whole number above zero, not {text!r}")
    return value


def _whole_from_zero(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        value = -1
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be a whole number from zero, not {text!r}")
    return value


class Terminated(KeyboardInterrupt):
    """A SIGTERM of the runner, raised where it lands so the paid run's row is still written."""


def _terminate(signum, frame):
    raise Terminated


def main(argv: list[str] | None = None) -> int:
    before = signal.getsignal(signal.SIGTERM) if hasattr(signal, "SIGTERM") else None
    try:
        return _round(argv)
    except Terminated as exc:
        # Only a paid run carries a row; a warm-up, a pause or setup cut short has none with `stopped_by`.
        cut = "; the run it cut short is on record with `stopped_by` `signal`" if getattr(exc, "row", None) else ""
        print(f"stopped: SIGTERM{cut}", file=sys.stderr)
        return 128 + signal.SIGTERM
    finally:
        # A caller in the same process, a test for one, gets back the handler it had.
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, signal.SIG_DFL if before is None else before)


def _round(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tasks", nargs="+", help="task ids (default: all)")
    parser.add_argument("--configs", nargs="+", help="configuration ids (default: all)")
    parser.add_argument("--extra-configs", type=Path, help="a JSON file of configurations to add to the shipped ones; "
                        "--configs must then name the ones to run")
    parser.add_argument("--runs", type=_whole_above_zero, default=1, help="runs of each task under each configuration")
    parser.add_argument("--first-run", type=_whole_from_zero, default=0, help="number of the first run, to go on from an earlier round")
    parser.add_argument("--seed", type=int, help="the run order's shuffle seed (default: a random one, recorded)")
    parser.add_argument("--batch", help="the batch name every row records; processes started together share one")
    parser.add_argument("--model", default="sonnet", help="the session model, the same for every configuration that sets none")
    parser.add_argument("--budget", type=_finite_above_zero, default=0.5, help="--max-budget-usd for each run")
    parser.add_argument("--max-total", type=_finite_above_zero, required=True, help="stop before total spend could pass this")
    parser.add_argument("--max-runs", type=_whole_above_zero, default=49,
                        help="the most runs this command may start; a round stays under 50")
    parser.add_argument("--timeout", type=_whole_above_zero, default=900, help="seconds before a run is killed")
    parser.add_argument("--claude", nargs="+", default=["claude"], help="the claude command as an argv prefix")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keep", type=Path, help="copy each run's scratch folder and transcripts here")
    parser.add_argument("--no-warm", dest="warm", action="store_false",
                        help="skip the one unrecorded request per arm and model that fills the prompt cache first")
    args = parser.parse_args(argv)
    if not can_start(0, args.budget, args.max_total):
        parser.error(f"--max-total {args.max_total:g} is below twice --budget {args.budget:g}, so no run can start; "
                     f"use --max-total {2 * args.budget:g} or more")
    if hasattr(signal, "SIGTERM"):  # else Python exits on it at once, leaving claude running and the paid run unwritten
        signal.signal(signal.SIGTERM, _terminate)

    tasks = [t for t in load_tasks() if not args.tasks or t["id"] in args.tasks]
    if args.extra_configs and not args.configs:
        parser.error("--extra-configs needs --configs naming the configurations to run")
    try:
        configs = [c for c in load_configs(args.extra_configs) if not args.configs or c["id"] in args.configs]
    except (OSError, ValueError) as exc:
        parser.error(f"can't load the configurations: {exc}")
    for flag, asked, found in (("--tasks", args.tasks, tasks), ("--configs", args.configs, configs)):
        known = {item["id"] for item in found}
        unknown = [i for i in asked or [] if i not in known]
        repeated = sorted({i for i in asked or [] if asked.count(i) > 1})
        if unknown:
            parser.error(f"{flag} matches no id: {', '.join(unknown)}")
        if repeated:
            parser.error(f"{flag} names an id more than once: {', '.join(repeated)}")
    # Each run has its own config folder, and a Keychain login is keyed to the folder, so it can't sign in.
    if not (any(os.environ.get(k) for k in AUTH) or provider_on(os.environ)):
        parser.error("set CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY (or turn a CLAUDE_CODE_USE_* provider switch on)")
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(2 ** 31)
    batch = args.batch or f"{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%SZ}-{seed}"
    # The file the installer's symlink names now: an update during the round moves the link, never this.
    claude = [os.path.realpath(shutil.which(args.claude[0]) or args.claude[0]), *args.claude[1:]]
    version = subprocess.run([*claude, "--version"], capture_output=True, text=True).stdout.strip()
    frozen, digest = freeze_plugin()
    copies = {patch_key({}): (frozen, digest)}
    try:
        # One copy per distinct patch; one that doesn't match exactly once stops the round before any run.
        for config in configs:
            if config.get("plugin") and patch_key(config) not in copies:
                try:
                    copies[patch_key(config)] = freeze_plugin(patch=config["patch"])
                except ValueError as exc:
                    parser.error(f"`{config['id']}`: {exc}")
        hashes = {c["id"]: copies[patch_key(c)][1] for c in configs if c.get("plugin")}
        options = {"claude": claude, "model": args.model, "budget": args.budget, "timeout": args.timeout,
                   "plugin_dir": frozen, "plugin_hash": digest, "frozen": copies,
                   "claude_version": version, "commit": _git_head(),
                   "dirty": _git_dirty(), "managed": managed_settings(), "seed": seed, "batch": batch,
                   "keep": str(args.keep) if args.keep else None,
                   # Earlier rows and kept runs hold graded answers: the results folder holds transcripts/ and limited/.
                   "hidden": answer_paths(str(args.out.parent), args.keep and str(args.keep)),
                   "transcripts": str(args.out.parent / "transcripts" / args.out.stem)}
        print(f"batch {batch}, seed {seed}", file=sys.stderr)
        if options["dirty"]:  # a hard stop would break local test runs
            print("warning: bench/ or plugins/ has uncommitted changes, and the page gives no verdict on rows from "
                  "uncommitted code (`bench_dirty`)", file=sys.stderr)
        limited = args.out.parent / "limited" / args.out.name
        warm = args.out.with_name(f"{args.out.name}.warm")  # not *.jsonl, so the page never reads it as runs
        # A run is paid for before its row is written, so every place a row or a kept run goes must take a write first.
        try:
            for target in (args.out, limited, warm):
                target.parent.mkdir(parents=True, exist_ok=True)
                new = not target.exists()
                with target.open("a", encoding="utf-8"):
                    pass
                if new:  # an empty results file would read as a batch with no runs
                    target.unlink()
            if args.keep:
                args.keep.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            parser.error(f"can't write the results or --keep: {exc}")
        try:
            before, aside = (rowfile.read(path, check_schema=False) if path.is_file() else [] for path in (args.out, limited))
            warmed = [json.loads(line) for line in warm.read_text(encoding="utf-8").splitlines()
                      if line.strip()] if warm.is_file() else []
        except ValueError as exc:
            parser.error(f"can't read the rows already in the results: {exc}")
        # The same command after a stop goes on from there: a run on record is skipped, but not one the bench stopped
        # or one on an earlier revision of its task, which the page leaves out.
        revision = {t["id"]: t.get("revision", 1) for t in tasks}
        counted = [r for r in before if (r.get("grade") or {}).get("verdict") != "stopped"
                   and r.get("task_revision") == revision.get(r.get("task"))]
        done = {(r.get("run"), r.get("task"), r.get("config")) for r in counted}
        paid = set(rowfile.credentials(before))  # the credentials on record; a run's `auth` is known only after it runs
        spent, errors, streaks = sum(r.get("total_cost_usd") or 0 for r in before + aside + warmed), 0, {}
        todo = [(n, task, config) for n, task, config in schedule(tasks, configs, args.runs, args.first_run, seed)
                if (n, task["id"], config["id"]) not in done]
        # The page gives no verdict over two Claude Code versions or two plugin builds, so a rerun mustn't mix them.
        versions = sorted({str(r.get("claude_version")) for r in counted} - {version})
        # Each row is read against its own configuration; a row of an arm this command doesn't run is left alone.
        ours = {c["id"]: c for c in configs}
        mine = [r for r in counted if r.get("config") in ours]
        builds = sorted({r["plugin_hash"] for r in mine if r.get("plugin_hash") not in (None, hashes.get(r["config"]))})
        mixed = settings_mismatch(mine, ours, {t["id"]: t for t in tasks}, args.model, args.timeout, args.budget)
        if todo and versions:
            parser.error(f"{args.out} holds runs on Claude Code {', '.join(f'`{v}`' for v in versions)} "
                         f"(`claude_version`) and this process resolved `{version}`, and the page gives no verdict over "
                         "two versions. Finish the batch on the version on record with --claude "
                         f"~/.local/share/claude/versions/{versions[0].partition(' ')[0]}, or write to a new --out")
        if todo and mixed:
            parser.error(f"{args.out} holds runs of an arm with other settings than this process would run it with: "
                         + "; ".join(f"`{name}` has {field} `{had}` on record and `{want}` now" for name, field, had, want in mixed)
                         + ". An arm mustn't mix settings, so run the same command as before, or write to a new --out")
        if todo and builds:
            commits = ", ".join(sorted({str(r.get("bench_commit"))[:7] for r in mine if r.get("plugin_hash") in builds}))
            parser.error(f"{args.out} holds router runs that loaded plugin build {', '.join(builds)} (`plugin_hash`) "
                         f"and this process froze {', '.join(sorted({*hashes.values()} or {digest}))}: plugins/model-router "
                         f"changed since, and the page gives no verdict over two builds. Check out the commit those runs ran from ({commits}) and run the "
                         "same command again, or write to a new --out")
        if len(todo) > args.max_runs:
            parser.error(f"this command would start {len(todo)} runs and --max-runs is {args.max_runs}: name fewer --tasks or "
                         "--configs, or pass a higher --max-runs")
        skipped = args.runs * len(tasks) * len(configs) - len(todo)
        if skipped:
            print(f"skipped {skipped} runs already in the results", file=sys.stderr)
        arms = {(config["id"], config.get("model", args.model)): config for _, _, config in todo} if args.warm else {}
        for (name, model), config in arms.items():
            for attempt in range(LIMIT_RETRIES + 1):
                if not can_start(spent, args.budget, args.max_total):
                    print(f"stopped: ${spent:.4f} spent, cap ${args.max_total}", file=sys.stderr)
                    return 1
                started = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
                try:
                    cost, error, reason = warm_up(config, options)
                except BaseException as exc:
                    cost, error = getattr(exc, "cost", 0.0), f"stopped: {exc!r}"
                    raise
                finally:
                    rowfile.append(warm, {"batch": batch, "config": name, "model": model, "started_at": started,
                                          "total_cost_usd": cost, "error": error})
                spent += cost
                print(f"warm-up {name} {model}: ${cost:.4f}, total ${spent:.4f}")
                met = retried(reason)
                if reason is None or reason in NO_RETRY or attempt == LIMIT_RETRIES:
                    break
                print(f"warm-up of {name} on {model} met {met}; pausing", file=sys.stderr)
                time.sleep(LIMIT_PAUSE * 2 ** attempt)
            if error:
                if reason is not None and reason not in NO_RETRY:
                    error = f"the retries ran out after {attempt + 1} tries; the last met {met}: {error}"
                print(f"stopped: the warm-up of {name} on {model} failed ({error}), so its first run would start on a "
                      "cold prompt cache and the arms would not compare; this process recorded no run", file=sys.stderr)
                return 2
        for run_index, task, config in todo:
            begin = time.time()
            for attempt in range(LIMIT_RETRIES + 1):
                if not can_start(spent, args.budget, args.max_total):  # a retry spends too
                    print(f"stopped: ${spent:.4f} spent, cap ${args.max_total}", file=sys.stderr)
                    return 1
                if not plugin_intact(config, options):
                    return copy_changed(config, spent)
                try:
                    row = run_one(task, config, options)
                except BaseException as exc:
                    row = getattr(exc, "row", None)
                    if row is not None:  # the run was paid for, so it goes on record where the loop would put it
                        row["run"], reason = run_index, filed_as(row, config, options)
                        if reason:
                            row["limited_reason"] = reason
                        rowfile.append(limited if reason else args.out, row)
                    raise
                row["run"] = run_index
                spent += row["total_cost_usd"]
                reason = filed_as(row, config, options)
                if reason is None:
                    break
                row["limited_reason"] = reason
                # Kept apart, outside results/*.jsonl, so the spend is on record but never a failed task.
                rowfile.append(limited, row)
                if reason == "plugin_changed":
                    return copy_changed(config, spent)
                if reason in NO_RETRY:
                    break
                if attempt == LIMIT_RETRIES:
                    print(f"stopped: {task['id']} {config['id']} still met {retried(reason)} after {LIMIT_RETRIES} "
                          f"pauses, ${spent:.4f} spent", file=sys.stderr)
                    return 2
                print(f"{task['id']} {config['id']} met {retried(reason)}; pausing", file=sys.stderr)
                time.sleep(LIMIT_PAUSE * 2 ** attempt)
            if row.get("limited_reason") in NO_RETRY:
                errors += 1
                if row["limited_reason"] in ARM_STOP:
                    streaks[config["id"]] = streaks.get(config["id"], 0) + 1
                print(f"{task['id']} {config['id']}: {NO_RETRY[row['limited_reason']]}, set aside: "
                      f"{(row['answer'] or row['stderr'])[:200]}", file=sys.stderr)
                if API_ERROR_STOP in (errors, streaks.get(config["id"])):
                    print(f"stopped: {API_ERROR_STOP} runs in a row set aside; check the key, the credit balance, the account's "
                          "model access, whether the sandbox can start, the plugin's load errors and the arm's effort and model", file=sys.stderr)
                    return 2
                continue
            errors = streaks[config["id"]] = 0
            if row["auth"] is not None and paid - {row["auth"]}:
                # The run is paid for, so its row goes beside --out, where it can be moved by hand.
                side = args.out.with_name(f"{args.out.name}.other-credential")
                rowfile.append(side, row)
                names = ", ".join(f"`{name}`" for name in sorted(paid))
                print(f"stopped: this run paid with `{row['auth']}`, but {args.out} holds runs paid with {names} (`auth`), "
                      f"and their costs don't compare. The run's row went to {side} instead; pick a new --out", file=sys.stderr)
                return 2
            rowfile.append(args.out, row)
            if row["auth"] is not None:
                paid.add(row["auth"])
            print(f"{task['id']} {config['id']} run {run_index}: passed={row['passed']} "
                  f"${row['total_cost_usd']:.4f} {time.time() - begin:.0f}s, total ${spent:.4f}")
            if row["grade"]["verdict"] == "broken":
                print(f"{task['id']}: its pass check broke ({row['grade']['reason']}); analyze sets this run aside",
                      file=sys.stderr)
        return 0
    finally:
        for folder, _ in copies.values():
            shutil.rmtree(Path(folder).parent, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
