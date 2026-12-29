"""Run bench tasks under each configuration through headless Claude Code and append one JSON line per run.

Example:
  python3 bench/run.py --tasks lookup-retry-limit bugfix-pagination --configs plugin defaults haiku-medium \\
      --runs 1 --budget 0.5 --max-total 3 --batch example-1 --out bench/results/example-1.jsonl
"""
from __future__ import annotations

import argparse
import datetime
import filecmp
import functools
import glob
import hashlib
import json
import math
import os
import pwd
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
sys.path.insert(0, str(ROOT / "tools"))
import quality  # noqa: E402
import record as router_record  # noqa: E402
import rowfile  # noqa: E402
from headless import running  # noqa: E402
from rowfile import is_secret  # noqa: E402
CLASSES = ("lookup", "implementation", "bugfix", "cross-module", "security-review", "root-cause", "design", "research",
           "document", "analysis", "operations")

# Every run starts from one environment: nothing a parent session, its plugins or the shell's subagent and effort settings
# put there, except provider switches and token auth; a configuration adds its own.
CLEARED = ("CLAUDE_", "CLAUDECODE",
           # What moves a run's cost or behaviour without a trace in its row: how long the cache lasts, when the
           # conversation is compacted, how long Bash may run and how tools load (https://code.claude.com/docs/en/env-vars.md).
           "ENABLE_PROMPT_CACHING_1H", "FORCE_PROMPT_CACHING_5M", "DISABLE_AUTO_COMPACT", "DISABLE_COMPACT",
           "BASH_DEFAULT_TIMEOUT_MS", "BASH_MAX_", "DISABLE_INTERLEAVED_THINKING", "ENABLE_TOOL_SEARCH",
           "SLASH_COMMAND_TOOL_CHAR_BUDGET")
# The switches that pick a provider. Others start alike, as CLAUDE_CODE_USE_POWERSHELL_TOOL, which adds a tool.
PROVIDERS = tuple(f"CLAUDE_CODE_USE_{p}" for p in ("BEDROCK", "VERTEX", "FOUNDRY", "ANTHROPIC_AWS",
                                                    "ANTHROPIC_GOOGLE_CLOUD", "MANTLE"))
KEPT = ("CLAUDE_CODE_OAUTH_TOKEN", *PROVIDERS)
# What an arm runs on or sends. A provider switch keeps them: Bedrock and Vertex take model IDs from the pins.
# ANTHROPIC_BASE_URL stays, so a gateway's token goes nowhere else.
STEERING = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_", "ANTHROPIC_SMALL_FAST_MODEL", "ANTHROPIC_BETAS",
            "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_CUSTOM_MODEL_OPTION", "DISABLE_PROMPT_CACHING", "MAX_THINKING_TOKENS")
# With no ceiling, --timeout alone ends a wait: by default `claude -p` stops an agent still working 10 minutes after the
# main conversation went idle, drops what it did and exits 0 (https://code.claude.com/docs/en/headless.md).
ISOLATION = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
             "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0"}
# dontAsk lets the file tools read the work dir without a rule and denies the rest; Edit rules cover Write too
# (https://code.claude.com/docs/en/permissions). A bare Read or Edit would approve them anywhere on the machine.
TOOLS = ("Bash", "Edit(./**)")  # ./ is the session's current directory, so `command` anchors it to the work folder
# Bash runs in the OS sandbox and is approved there without a prompt (https://code.claude.com/docs/en/sandboxing).
SANDBOX = {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False, "failIfUnavailable": True}
# Where macOS's own Python keeps the compiled form of what it runs, a check with its answers among it, by the source's path.
COMPILED = "~/Library/Caches/com.apple.python"
# The sandbox reads most of the machine by default and has no built-in credential list.
CREDENTIAL_FILES = ("~/.ssh", "~/.aws", "~/.azure", "~/.config/gcloud", "~/.config/gh", "~/.config/git/credentials",
                    "~/.docker", "~/.gnupg", "~/.kube", "~/.netrc", "~/.npmrc", "~/.pypirc", "~/.git-credentials",
                    "~/.claude", "~/.claude.json", "~/.config/model-router-bench/api-key", "~/.config/model-router-bench/token")
# `private` hides the rest of the home too, but for these folders, where programs a run may start keep what they read,
PROGRAMS = ("~/Library/Python", COMPILED, "~/.local/lib", "~/.local/share/claude", "~/.local/share/uv/python",
            "~/.local/share/uv/tools", "~/.local/share/pipx/venvs", "~/.rustup", "~/.gitconfig", "~/.config/git")
# and these beside a program folder, as `lib` is beside `~/.nvm/versions/node/v22/bin`. Any other name there can hold a login.
BESIDE = ("lib", "lib64", "libexec", "include", "share", "extensions", "gems", "installs", "pkg", "specifications", "toolchains",
          "tools", "version", "versions")
# Folders of this machine that can hold a copy of this repository, whose tasks come with their answers, or a round's kept work.
COPIES = ("~/.config/model-router-bench", "~/.claude/plugins", "~/.cache")
# Where Claude Code reads managed settings from (https://code.claude.com/docs/en/managed-settings.md).
MANAGED_SETTINGS = ("/Library/Application Support/ClaudeCode/managed-settings.json",
                    "/Library/Application Support/ClaudeCode/managed-settings.d",
                    "/Library/Managed Preferences/com.anthropic.claudecode.plist",
                    "/etc/claude-code/managed-settings.json", "/etc/claude-code/managed-settings.d")
AUTH = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY")
# Every run's scratch folder sits here, so one sandbox rule hides the others' work from it. Short and unresolved:
# the run's CLAUDE_CODE_TMPDIR is its scratch folder, and one over about 30 bytes falls back to the shared temp folder.
RUNS = Path("/tmp") / f"mrb-{os.getuid()}"
VAR_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # what sandbox.credentials.envVars accepts
# A subagent_type is model-written and reaches the page, so anything else counts as "invalid".
AGENT_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
# The shell's directories can name the checkout, whose tasks hold the reference answers. BASH_ENV and ENV name a file each
# shell of a run would read first, which can set a secret again that the sandbox took out; ZDOTDIR does that for zsh.
DROPPED = ("PWD", "OLDPWD", "BASH_ENV", "ENV")
# What an eval or a developer set for one run of their own; a configuration's own env still sets one.
EVAL = "EVAL_"
# A configuration's `"prompt": "plain"` sends the brief alone, so a run is told nothing about delegating.
PLAIN = "{brief}"
# Every other configuration's: the `delegate` of a row's `prompt`.
PROMPT = ("You coordinate the task below. Hand the reading, editing and checking to subagents with the Agent tool, as many as "
          "the work needs, and check what they return before you answer; don't read or edit the files yourself. When the work "
          "is done, reply with the final answer.\n\nTask: {brief}")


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
        if not isinstance(added, list) or not all(isinstance(config, dict) for config in added):
            raise ValueError(f"{extra} is not a list of configurations")
        configs += added
        for config in added:
            check_config(config)
    names = [c["id"] for c in configs]
    if len(set(names)) != len(names):
        raise ValueError(f"configuration ids used twice: {', '.join(sorted({n for n in names if names.count(n) > 1}))}")
    return configs


def prompt(task: dict, config: dict) -> str:
    """The prompt that has the session coordinate subagents, or the brief alone for a configuration whose prompt is plain."""
    return (PLAIN if config.get("prompt") == "plain" else PROMPT).format(brief=task["brief"])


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
        found = text.count(item["old"])
        if found != 1:
            raise ValueError(f"patch of {item['file']}: the old text is there {found} times, not once")
        path.write_bytes(text.replace(item["old"], item["new"]).encode("utf-8"))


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


def freeze_tasks(tasks: list[dict], folder: Path) -> list[dict]:
    """`tasks` from a copy in `folder`, made once for the same reason as the plugin's. The helpers their checks load lie beside them."""
    for helper in {path for t in tasks for path in t["dir"].parent.glob("*.py")}:
        shutil.copy(helper, folder)
    return [{**t, "dir": Path(shutil.copytree(t["dir"], folder / t["id"], copy_function=shutil.copy))} for t in tasks]


def patch_key(config: dict) -> str:
    """What names the plugin copy a configuration loads: its patch, so equal patches share one copy."""
    return json.dumps(config.get("patch") or [], sort_keys=True)


def frozen_copy(config: dict, options: dict) -> tuple[str, str]:
    """The frozen plugin folder and its hash for a configuration."""
    return options["frozen"][patch_key(config)]


def plugin_intact(config: dict, options: dict) -> bool:
    """Whether the frozen copy a router configuration loads still hashes as it did when made; True for the others."""
    if not config.get("plugin"):
        return True
    folder, digest = frozen_copy(config, options)
    try:
        return plugin_hash(Path(folder)) == digest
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
    """The managed settings sources on this machine, a macOS profile for this user alone among them; a run loads them whatever its own
    settings say."""
    mine = [f"/Library/Managed Preferences/{pwd.getpwuid(os.getuid()).pw_name}/com.anthropic.claudecode.plist"] if sys.platform == "darwin" else []
    return [p for p in (*MANAGED_SETTINGS, *mine) if os.path.exists(p)]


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
    found += [Path(p) / f"claude-{os.getuid()}" for p in ("/tmp", os.environ.get("CLAUDE_CODE_TMPDIR")) if p]
    found += [Path(p).expanduser() for p in COPIES]
    found += [Path(p) for p in extra if p]
    places = list(dict.fromkeys(q for p in found for q in (p.absolute(), p.resolve())))
    # The compiled copies of each place alone: the same folder holds the standard library, which every python3 start reads.
    caches = [Path(p).expanduser() for p in (COMPILED, sys.pycache_prefix) if p]
    return list(dict.fromkeys(map(str, places + [Path(c, *p.parts[1:]) for c in caches for p in places])))


def _both(path: Path) -> list[str]:
    return list(dict.fromkeys([str(path), str(path.resolve())]))


def _under(path: str, folder: str) -> bool:
    return Path(path) == Path(folder) or Path(folder) in Path(path).parents


def git_files() -> list[str]:
    """The files the person's own Git settings name. Git reads each at every start, and stops where it may not read an included one."""
    def ask(*args: str) -> list[str]:
        try:
            return subprocess.run(["git", "config", "--global", "--includes", *args], capture_output=True, text=True).stdout.splitlines()
        except OSError:  # no Git here
            return []
    read = {line.partition("\t")[0].removeprefix("file:") for line in ask("--show-origin", "--name-only", "--list")}
    return sorted(read) + [line.partition(" ")[2] for line in ask("--type=path", "--get-regexp", r"^core\.(excludes|attributes)file$")]


def private(path: str, *needed: Path | str) -> list[str]:
    """Everything in the home but `needed` and what the programs on `path` read: startup files and their backups, histories,
    keychains, other projects and each tool's own logins, whatever their names. Read anew for each run, so it covers new files."""
    home, stay = Path.home().resolve(), [Path(p).expanduser() for p in (*PROGRAMS, *git_files())]
    for folder in (Path(p).resolve() for p in path.split(os.pathsep) if p):
        stay += [folder, *(folder.parent / name for name in BESIDE if folder.parent not in (home, home / ".local"))]
    stay = {Path(p).resolve() for p in (*stay, *needed)}
    above, found = {q for p in stay for q in p.parents}, []

    def walk(folder: Path) -> None:
        try:
            inside = sorted(folder.iterdir())
        except OSError:  # not there, or closed by the system
            return
        kept = [p.name.casefold() for p in inside if p in stay or p in above]
        for p in inside:
            if p in stay:
                continue
            if p.is_symlink():  # it holds nothing itself, but a startup file can be a link out of the home
                if folder == home and p.name.startswith(".") and p.is_file() and p.resolve() not in stay:
                    found.append(str(p.resolve()))
            elif p in above:
                walk(p)
            else:  # `.zsh*` for `.zshrc.bak`: the shortest start that no kept name shares, since 700 paths would slow each command down
                starts = (p.name[:n] for n in range(1, len(p.name) + 1))  # in any case, as on macOS `L*` hides `lib` as well
                start = next((s for s in starts if not any(k.startswith(s.casefold()) for k in kept)), "*")
                found.append(str(p) if re.search(r"[*?\[\]]", f"{folder}{start}") else f"{folder}{os.sep}{start}*")
    walk(home)
    return list(dict.fromkeys(found))


def settings(env: dict, hidden: list[str] | None = None, own: str | None = None) -> dict:
    """The one --settings JSON a run gets: credentials, the rest of the home but its programs, the answers and other runs' scratch
    folders kept from sandboxed commands, and the answers kept from the file tools."""
    hidden = answer_paths() if hidden is None else hidden
    sandbox = {**SANDBOX,
               # The narrower allowRead re-opens the run's own folder under RUNS (https://code.claude.com/docs/en/sandboxing).
               "filesystem": {"denyRead": [*hidden, *_both(RUNS)], "allowRead": _both(Path(own)) if own else []},
               "credentials": {
                   "files": [{"path": path, "mode": "deny"} for path in dict.fromkeys([*CREDENTIAL_FILES, *private(env.get("PATH", ""))])],
                   "envVars": [{"name": name, "mode": "deny"} for name in sorted(env)
                               if is_secret(name, env[name]) and VAR_NAME.fullmatch(name)]}}
    # The sandbox doesn't cover the file tools; deny rules do, except over the run's own folder, since no rule
    # re-opens a denied path (https://code.claude.com/docs/en/permissions).
    rules = [f"{tool}(//{path.lstrip('/')}/**)" for path in hidden if not (own and _under(own, path))
             for tool in ("Read", "Edit")]
    return {"sandbox": sandbox, "permissions": {"deny": rules}}


def provider_on(env) -> bool:
    return any(env.get(k, "").strip().lower() in ("1", "true", "yes", "on") for k in PROVIDERS)


def anchored(tools: tuple, work: Path) -> tuple:
    """`tools` with each `Read(./**)` and `Edit(./**)` pinned to the work folder. `./` follows a Bash `cd`, which denied a
    Write once the session sat in a subfolder; `//` is an absolute path (https://code.claude.com/docs/en/permissions.md),
    given as spelled and resolved, since /tmp is /private/tmp on macOS."""
    return tuple(rule for t in tools for rule in (
        [f"{t[:-6]}(/{w}/**)" for w in _both(work)] if t.endswith("(./**)") else [t]))


def command(prompt: str, config: dict, options: dict, base_env: dict) -> tuple[list[str], dict]:
    provider = provider_on(base_env)
    env = {k: v for k, v in base_env.items()
           if k not in DROPPED and not k.upper().startswith(EVAL)
           and (k in KEPT or not k.startswith(CLEARED)) and (provider or not k.startswith(STEERING))}
    env.update(ISOLATION)
    if env.get("CLAUDE_CODE_OAUTH_TOKEN") and not (provider or env.get("ANTHROPIC_API_KEY") or env.get("ANTHROPIC_AUTH_TOKEN")):
        # What a subscription's main conversation gets, until its plan's limit is passed: a round can cross that line, and no row would
        # say so (https://code.claude.com/docs/en/prompt-caching.md#which-ttl-each-request-gets).
        env["CLAUDE_CODE_PROMPT_CACHE_TTL"] = "1h"
    if options.get("config_dir"):
        # The run's own config folder: ~/.claude.json, settings, plugins and transcripts all live under it.
        env.update({"CLAUDE_CONFIG_DIR": options["config_dir"], "CLAUDE_CODE_PROJECT_DIR_NAME": "run"})
    if options.get("scratch"):
        # Else sandboxed commands get /tmp/claude-<uid>, which every session on the machine shares.
        env["CLAUDE_CODE_TMPDIR"] = options["scratch"]
        # A folder nobody makes: zsh finds no startup file there, and the person's ~/.zshenv can export their tokens.
        env["ZDOTDIR"] = str(Path(options["scratch"]) / "zsh")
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
    tools = TOOLS
    if options.get("scratch"):
        tools = anchored(tools, Path(options["scratch"]) / "work")
        # A sandboxed command's temp files land here, and the session reads them back.
        tools += anchored(("Read(./**)",), Path(options["scratch"]) / f"claude-{os.getuid()}")
    return cmd + ["--allowedTools", *tools], env


LIMIT_RETRIES = 5
LIMIT_PAUSE = 60  # seconds before the first retry; each later pause is twice as long
API_ERROR_STOP = 3  # account errors, in a row, that stop the bench: the key or the account is wrong
# The messages Claude Code prints when the API refuses for a limit (https://code.claude.com/docs/en/errors.md).
LIMIT_MESSAGE = (r"API Error: (?:Repeated )?(?:429|529)\b|Request rejected \(429\)|"
                 r"Server is temporarily limiting requests|You've hit your (?:session|weekly|Opus|Sonnet) limit|"
                 r"API Error: Server error mid-response")


# What Claude Code prints when the network goes away: an API Error naming a network code, or a response cut off or never begun.
NETWORK_MESSAGE = (r"API Error: [^\n]*\((?:ENOTFOUND|ENETUNREACH|ECONNRESET|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN)\)|"
                   r"API Error: (?:Can't reach the API server|No internet route|Unable to connect to API\b(?!:)|"
                   r"Connection (?:lost|refused|dropped)|Your computer went to sleep|"
                   r"The response (?:stopped arriving|stalled|stream was malformed)|Part of the response never arrived|"
                   r"No response from API|Stream idle timeout|Request timed out)|Connection lost|Request timed out(?:\.|\s*$)")


# What ends a run when the account can't pay or may not use the model, before or part-way through the task
# (https://code.claude.com/docs/en/errors.md, https://platform.claude.com/docs/en/api/errors.md).
ACCOUNT_MESSAGE = (r"(?:API Error: \d{3}\b[^\n]*?)?(?:Credit balance (?:is )?too low|Usage credits ran out|"
                   r"You've hit your [^\n·]*?(?:spend limit|usage limit|shared budget)|"
                   r"You have reached your (?:specified )?(?:workspace )?API usage limits|Invalid API key|"
                   r"Failed to authenticate|OAuth token (?:revoked|has expired)|Your account is on hold|"
                   r"Your ANTHROPIC_API_KEY belongs to a disabled organization|This organization has been disabled|"
                   r"Your organization has disabled|There's an issue with the selected model|Model '[^'\n]*' not found)")


def refusal(row: dict) -> str | None:
    """Why the API didn't serve the task ("limit", "network", "api_error" or "api_rejected"), else None, read only from
        an errored run's status or Claude Code's own message, never from task text. A run the time limit stopped counts
        only when it was waiting on a failing API at that moment: retries it got past are part of the run."""
    retries = row.get("api_retries") or {}
    if row.get("stopped_by") == "timeout" and retries.get("at_end"):
        last = retries.get("status")
        return "network" if last is None else "limit" if last == 429 or 500 <= last <= 599 else None
    if not (row.get("is_error") or row.get("exit_code")):
        return None
    status = row.get("api_error_status")
    if status in (429, 529) or isinstance(status, int) and 500 <= status <= 599:
        return "limit"
    if row.get("api_error_status") in (401, 402, 403):  # authentication, billing, permission
        return "api_error"
    answer, stderr = str(row.get("answer") or ""), str(row.get("stderr") or "")
    for reason, message in (("limit", LIMIT_MESSAGE), ("network", NETWORK_MESSAGE), ("api_error", ACCOUNT_MESSAGE)):
        if re.match(rf"\s*(?:{message})", answer) or re.search(message, stderr):
            return reason
    # Claude Code 2.1.357 reports a rejected 400 as subtype success, is_error, cost 0, 1 turn; a later turn is real work.
    if (row.get("total_cost_usd") == 0 and isinstance(status, int) and 400 <= status <= 499
            and (row.get("num_turns") or 0) <= 1):
        return "limit" if status in (408, 409) else "api_rejected"  # a timeout or a conflict clears on a retry
    # No spend means no model reply, so no tool ran.
    if row.get("total_cost_usd") == 0 and row.get("subtype") != "error_during_execution":
        return "api_error"
    return None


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
    check_hash: str  # what the check is made of, so a row says which check graded it
    sandbox: str | None = None  # what the check ran in: "sandbox-exec", "bwrap", or None for no sandbox
    score: Optional[dict] = None  # {"found", "of", "stray"} for a check that counts items, else None

    @property
    def passed(self) -> bool:
        return self.verdict == "pass"


# What lies in a task's folder and beside the tasks, and decides no verdict. Anything else counts, so a new file can't be missed.
UNGRADED = {"wrong", "right", "task.json", "generate.py"}
TASK_WRITERS = {"depthgen.py", "fixturegen.py", "reviewgen.py"}


def check_hash(check: Path) -> str:
    """A hash of all that can change a task's verdict: its folder but for UNGRADED, and the helpers that checks share."""
    folder = Path(check).parent
    files = {path.relative_to(folder).as_posix(): path for path in _plugin_files(folder)
             if path.relative_to(folder).parts[0] not in UNGRADED and path.name != ".DS_Store"}
    files.update({f"../{path.name}": path for path in sorted(folder.parent.glob("*.py")) if path.name not in TASK_WRITERS})
    digest = hashlib.sha256()
    for name, path in files.items():
        digest.update(name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()[:16]


def task_hash(task: dict) -> str:
    """A hash of what a run was asked: the brief and the files of `repo/`. An answer to another one doesn't compare with later ones."""
    return hashlib.sha256(f"{task['brief']}\0{plugin_hash(task['dir'] / 'repo')}".encode()).hexdigest()[:16]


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


def uncopyable(folder: str, names: list[str]) -> list[str]:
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
        and what else is `private` unreadable, writes only under `scratch`), with its name, or ([], None) where neither
        sandbox-exec (macOS) nor bwrap (Linux) can start."""
    own = os.path.realpath(scratch)
    hidden = [os.path.realpath(os.path.expanduser(p)) for p in CREDENTIAL_FILES]
    hidden += private(os.environ.get("PATH", ""), BENCH, sys.prefix, sys.base_prefix)
    if sys.platform == "darwin" and _can_sandbox("sandbox-exec"):
        def paths(items: list[str]) -> str:  # `ü` stays as it is, since \u00fc would name another file
            return " ".join(f"(prefix {json.dumps(p[:-1], ensure_ascii=False)})" if p.endswith("*") else
                            f"(subpath {json.dumps(p, ensure_ascii=False)})" for p in items)
        return ["sandbox-exec", "-p", f"(version 1)(allow default)(deny network*)(deny file-read* {paths(hidden)})"
                f"(deny file-write* (require-not (require-any {paths([own, '/dev'])})))"], "sandbox-exec"
    if sys.platform.startswith("linux") and _can_sandbox("bwrap"):
        masks = [arg for p in (q for h in hidden for q in (glob.glob(h) if h.endswith("*") else [h])) if os.path.lexists(p)
                 for arg in (("--tmpfs", p) if os.path.isdir(p) else ("--ro-bind", "/dev/null", p))]
        return ["bwrap", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--bind", own, own, "--unshare-net",
                "--die-with-parent", *masks, "--"], "bwrap"
    return [], None


def path_limit(folder: Path) -> int:
    """The length in bytes a path under `folder` must stay below, from its nearest existing folder."""
    while not folder.exists() and folder.parent != folder:
        folder = folder.parent
    value = os.pathconf(folder, "PC_PATH_MAX")
    return value if value > 0 else 1024  # -1 is a limit the system leaves open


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
        return [*uncopyable(folder, names), *(n for n in names if len(os.fsencode(n)) >= room)]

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
    if not work.is_dir():
        return Grade("fail", "the run removed its work folder", digest)
    scratch = Path(tempfile.mkdtemp(prefix="mrbench-grade-", dir=runs_folder()))
    jail, sandbox = grade_sandbox(scratch)
    try:
        copy = scratch / "work"
        if not os.access(work, os.R_OK | os.X_OK):  # the ignore callback never sees the root, and the harness owns it
            os.chmod(work, stat.S_IRWXU)
        shutil.copytree(work, copy, symlinks=True, ignore=uncopyable)
        with running([*jail, sys.executable, "-I", "-c", _LAUNCH, str(check), str(copy), str(answer)], cwd=scratch,
                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                     env={**grading_env(dict(os.environ)), "TMPDIR": str(scratch)}) as proc:
            out, err = proc.communicate(timeout=timeout)
        res = subprocess.CompletedProcess(proc.args, proc.returncode, out, err)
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


def session_dir(env: dict) -> Path:
    """The run's transcripts: <config>/projects/<CLAUDE_CODE_PROJECT_DIR_NAME> (https://code.claude.com/docs/en/env-vars)."""
    return Path(env["CLAUDE_CONFIG_DIR"]) / "projects" / env["CLAUDE_CODE_PROJECT_DIR_NAME"]


def _json_lines(text: str) -> list[dict]:
    """The JSON objects among the lines of `text`, skipping every other line."""
    found = []
    for line in text.split("\n"):  # not splitlines(): a message can hold U+2028
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return [event for event in found if isinstance(event, dict)]


def read_stream(stdout: str) -> tuple[dict, dict, dict[str, int], list[dict]]:
    """The init event, the result, the subagents started by type and each Agent call in order, skipping a line that isn't
    a JSON object and a tool_use id seen before. An agent's report starts another turn, which ends in a result line of its
    own, so the result is the last line with every line's turns, `duration_ms` and denied calls, and `replies`, what each
    line answered. Its `work_cut` says whether background work was killed with no reply after it, so the run ended there."""
    init, results, started, calls, cut = {}, [], {}, {}, False
    for event in _json_lines(stdout):
        if event.get("type") == "system" and event.get("subtype") == "init" and not init:
            init = event
        elif event.get("type") == "result":
            results.append(event)
        elif event.get("type") == "system" and event.get("subtype") == "task_updated":
            patch = event.get("patch") if isinstance(event.get("patch"), dict) else {}
            cut = cut or patch.get("status") == "killed"
        elif event.get("type") == "assistant":
            cut = False
            message = event.get("message") if isinstance(event.get("message"), dict) else {}
            parent = event.get("parent_tool_use_id")
            mine = calls.get(parent) if isinstance(parent, str) else None
            if mine and mine["ran_on"] is None and isinstance(message.get("model"), str):
                mine["ran_on"] = message["model"]
            for block in message.get("content") or []:
                if (isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Agent"
                        and block.get("id") not in calls):
                    call = block.get("input") if isinstance(block.get("input"), dict) else {}
                    kind = call.get("subagent_type") or "general-purpose"
                    if not isinstance(kind, str) or not AGENT_NAME.fullmatch(kind):
                        kind = "invalid"
                    started[kind] = started.get(kind, 0) + 1
                    calls[block.get("id")] = {"agent": kind, "named_model": call.get("model") or None,
                                              "named_effort": call.get("effort") or None, "ran_on": None}
    result = dict(results[-1]) if results else {}
    if result:
        for key in ("num_turns", "duration_ms"):
            counts = [r[key] for r in results if isinstance(r.get(key), (int, float))]
            result[key] = sum(counts) if counts else None
        result["permission_denials"] = [d for r in results for d in r.get("permission_denials") or []]
        result["replies"] = [r["result"] for r in results if isinstance(r.get("result"), str) and r["result"]]
        result["work_cut"] = cut
    return init, result, started, list(calls.values())


def api_retries(stdout: str) -> dict:
    """The requests Claude Code sent again: how many, the last one's HTTP `status`, null when no answer came, and
        whether the stream ends with one (`at_end`), so the session was still waiting on the API."""
    count, status, last = 0, None, {}
    for last in _json_lines(stdout):
        if last.get("subtype") == "api_retry":
            count, status = count + 1, last.get("error_status")
    return {"count": count, "status": status, "at_end": last.get("subtype") == "api_retry"}


def over_budget(result: dict, budget: float) -> bool:
    """Whether --max-budget-usd ended the run. When its agents reach the cap while the main conversation waits for them,
        Claude Code kills them and still reports a success (https://code.claude.com/docs/en/headless.md)."""
    cost = result.get("total_cost_usd")
    return result.get("subtype") == BUDGET_STOP or bool(
        result.get("work_cut") and isinstance(cost, (int, float)) and cost >= budget)


def loaded_plugins(init: dict) -> list[str]:
    """The plugins system/init lists as `<name>@<where from>`, without the ones built into Claude Code. One given with
        --plugin-dir is `@inline` (seen on 2.1.357), which is also what a list with no source gets."""
    found = [str(p.get("source") or f"{p.get('name')}@inline") for p in init.get("plugins") or [] if isinstance(p, dict)]
    return [name for name in found if not name.endswith("@builtin")]


def plugin_loaded(init: dict) -> bool:
    """Whether system/init lists the arm's own copy of the router among the loaded plugins and reports no plugin errors."""
    return f"{_plugin_name()}@inline" in loaded_plugins(init) and not init.get("plugin_errors")


def other_plugins(init: dict, config: dict) -> list[str]:
    """The plugins a run loaded beside the arm's own router, as an organization's managed settings can add them."""
    found = loaded_plugins(init)
    if config.get("plugin") and f"{_plugin_name()}@inline" in found:
        found.remove(f"{_plugin_name()}@inline")
    return found


PRICES = json.loads((BENCH / "prices.json").read_text(encoding="utf-8"))


def price(model_id: str) -> dict | None:
    """List prices for a full model ID, or None for a version the table doesn't list, since a near match never counts:
        a new version is often priced differently."""
    return PRICES.get(re.sub(r"-\d{8}$", "", (model_id or "").lower().split("[")[0]))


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


def message_usd(message: dict) -> float | None:
    """One transcript message's list-price cost, the five-minute and one-hour cache writes priced apart; None for a
    model with no price, and 0 for a message with no tokens, like an error notice."""
    usage = message["usage"]
    tokens = {k: v for k, v in usage.items() if isinstance(v, (int, float))}
    tokens.update({k: v for k, v in (usage.get("cache_creation") or {}).items() if isinstance(v, (int, float))})
    cost = list_cost(message.get("model") or "", tokens)
    return 0.0 if cost is None and not any(tokens.values()) else cost


def transcript_messages(path: Path) -> dict[str, dict]:
    """The priced messages of one transcript by id; streamed lines repeat a message's usage, so the last line wins."""
    messages = {}
    try:
        events = _json_lines(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return messages
    for event in events:
        message = event.get("message")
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
        for mid, message in transcript_messages(path).items():
            cost = message_usd(message)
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


def stamped(path: Path) -> list[tuple[float, dict]]:
    """A transcript's entries that carry a timestamp, in file order, as (seconds since the epoch, entry)."""
    out = []
    try:
        entries = _json_lines(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return out
    for entry in entries:
        try:
            out.append((datetime.datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp(), entry))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return out


def _blocks(entry: dict) -> list[dict]:
    content = entry.get("message", {}).get("content") if isinstance(entry.get("message"), dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _turn_ended(entries: list[tuple[float, dict]], before: float) -> bool:
    """Whether the last message before `before` is the model's, with every tool call before then answered."""
    last, asked, answered = None, set(), set()
    for when, entry in entries:
        if when < before and entry.get("type") in ("user", "assistant"):
            last = entry["type"]
            asked |= {b.get("id") for b in _blocks(entry) if b.get("type") == "tool_use"}
            answered |= {b.get("tool_use_id") for b in _blocks(entry) if b.get("type") == "tool_result"}
    return last in (None, "assistant") and asked <= answered


def wakeup_wait(folder: Path, ended: float) -> int | None:
    """The milliseconds a run sat idle on a wakeup it had set with `ScheduleWakeup`, from its transcripts, None when `folder`
    holds no session transcript. A headless session doesn't exit while one is pending. For each wakeup that fired it is
    the time since the last entry any transcript wrote before it, and for one still pending at `ended`, the run's end in
    seconds since the epoch, the time from that last entry to the end. Counted only when the session and every subagent
    had ended their turn."""
    mains = sorted(folder.glob("*.jsonl")) if folder.is_dir() else []
    if not mains:
        return None
    total = 0.0
    for main in mains:
        entries, pending = stamped(main), False
        subs = [stamped(p) for p in sorted(main.with_suffix("").rglob("*.jsonl"))]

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
                        pending = False
                    elif isinstance(given, dict) and isinstance(given.get("prompt"), str):
                        pending = True
            elif entry.get("type") == "user" and entry.get("wakeupSource"):  # Claude Code's mark on the prompt a wakeup delivers
                total += idle(when)
                pending = False
        if pending:
            total += idle(ended)
    return round(total * 1000)


def router_kept(env: dict) -> dict | None:
    """What the router kept of a run: its counts (tools/record.py `usage`), and `told`, which holds `work` where the conversation
        was told that nothing had checked an agent's work. None where it counted no call."""
    config = Path(env["CLAUDE_CONFIG_DIR"])
    kept = router_record.usage(config)
    return kept and {**kept, "told": ["work"] if router_record.warned(router_record.books(config)) else []}


def agent_types(env: dict) -> dict[str, str]:
    """Each subagent's type by id, from the saved session's subagents/agent-<id>.meta.json (a layout no page documents;
        seen on Claude Code 2.1.357), read by the spend split and the `router_silent` check."""
    types = {}
    for meta in session_dir(env).glob("*/subagents/agent-*.meta.json"):
        try:
            types[meta.name[len("agent-"):-len(".meta.json")]] = json.loads(meta.read_text(encoding="utf-8"))["agentType"]
        except (OSError, ValueError, KeyError):
            continue
    return types


def spend_by_agent(types: dict[str, str], priced: dict) -> dict[str, float]:
    """A run's spend by agent type: each subagent priced from its own transcript (`priced`, from `transcript_spend`), and
        `main` the main transcript's own price. The run's total stays as Claude Code reports it; `cost_gap` says how far the
        parts are from it."""
    spend: dict = {}
    for agent_id, usd in priced["agents"].items():
        who = types.get(agent_id, "unknown")
        spend[who] = round(spend.get(who, 0.0) + usd, 6)
    return {**spend, "main": round(priced["main"], 6)}


def cost_gap(spend: dict | None, total: object) -> float | None:
    """The run's total minus the sum of its priced parts; negative when the parts add up to more than the total. None
    when either is unknown."""
    if not spend or not isinstance(total, (int, float)) or isinstance(total, bool):
        return None
    return round(total - sum(spend.values()), 6)


def routed_calls(kept: dict) -> list[dict]:
    """A router run's calls, one row each with the agent and the level the router gave it, null where it gave none."""
    return [{"agent": agent, "level": level} for agent, counts in kept["agents"].items() for level, n in
            [*counts["levels"].items(), (None, counts["calls"] - sum(counts["levels"].values()))] for _ in range(n)]


def _text(value) -> str:
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")


def _git_head() -> str | None:
    res = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return res.stdout.strip() or None


CODE = ("bench", "plugins", "tools/headless.py", "tools/record.py")  # the plugin, and all that a run loads of the repository


def _git_dirty() -> bool:
    """Whether CODE has changes HEAD doesn't hold, so bench_commit isn't the code that ran; the bench's own output under
        bench/results/ isn't code, so a results file written earlier in a run doesn't count."""
    res = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", *CODE, ":(exclude)bench/results"], capture_output=True, text=True)
    return res.returncode != 0 or bool(res.stdout.strip())  # outside Git no commit names the code either


FINAL_FILE_CHARS = 20_000  # kept per file
FINAL_ROW_CHARS = 160_000  # kept per row, the reply and every file together, so that each task's right answer fits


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
    if RUNS.stat().st_uid != os.getuid():
        raise RuntimeError(f"{RUNS} belongs to another user")
    return RUNS


GRACE = 5  # seconds the session's processes get to exit on SIGTERM before SIGKILL


def end_session(proc: subprocess.Popen) -> None:
    """Ends every process the session started, which outlive claude when it is killed and can outlive it when it exits:
        its process group gets SIGTERM, then SIGKILL if a member still runs GRACE seconds later."""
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
        raises with the output read by then. timing["ended"] is when claude's wait ends, before its group is ended, and
        timing["unstarted"] says that no claude could be started."""
    held = Held()  # a signal raised inside Popen would leave a claude that nothing here can end
    try:
        held.start()
        # `claude -p` adds what it reads from stdin to the prompt, and waits 3 seconds for an open pipe with nothing in it.
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, start_new_session=True)
    except BaseException as exc:
        timing["unstarted"] = isinstance(exc, OSError)
        held.drop()
        raise
    try:
        held.end()
        out, err = proc.communicate(timeout=timeout)
    except BaseException:
        timing["ended"] = time.monotonic()
        end_session(proc)
        proc.wait()  # a timeout already holds the output read so far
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
        out["diff_stats"] = quality.diff_stats(task["dir"] / "repo", final, work)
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
        asked = task_hash(task)  # now, since somebody can change the task while the run goes on
        cmd, env = command(prompt(task, config), config,
                           {**options, "config_dir": str(scratch / "config"), "scratch": str(scratch)}, dict(os.environ))
    except BaseException:
        shutil.rmtree(scratch, ignore_errors=True)
        raise
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    clock, began, timing = time.monotonic(), time.time(), {}
    stdout, stderr, code, wall_ms, result, init, started_agents, calls = "", "interrupted", None, None, {}, {}, {}, []
    routed, types, final, graded, kept, stopped, priced, transcripts = None, {}, None, None, None, None, None, None
    spent, extras, waited = None, {}, None
    stopped_by = None
    # Once claude starts the run costs money, so whatever stops it (a timeout, an interrupt or a signal), the row is still built
    # and the scratch removed; with no result it is priced from its transcripts, or charged the whole budget.
    try:
        try:
            stdout, stderr, code = run_claude(cmd, work, env, options["timeout"], timing)
        except subprocess.TimeoutExpired as exc:
            stdout, stderr, code, stopped_by = _text(exc.stdout), "timed out", None, "timeout"
        init, result, started_agents, calls = read_stream(stdout)
        if over_budget(result, options["budget"]):
            stopped_by = "budget"
        answer = "\n\n".join(result.get("replies") or [])
        (scratch / "answer.txt").write_text(answer, encoding="utf-8")
        if not isinstance(result.get("total_cost_usd"), (int, float)) or result.get("subtype") == "error_during_execution":
            priced = transcript_cost(session_dir(env))
        # Read before grading: the check also runs the code the run left, which could rewrite these files.
        routed = router_kept(env) if config.get("plugin") else None
        types = agent_types(env)
        spent = transcript_spend(session_dir(env))
        waited = wakeup_wait(session_dir(env), began + timing.get("ended", time.monotonic()) - clock)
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
        if isinstance(exc, Terminated) and graded is None:  # one that was graded has its result, whatever came after
            stopped_by = "signal"
        if priced is None:
            priced = transcript_cost(session_dir(env))
    if options.get("held"):  # from here to the row's write nothing runs that a signal needs to stop
        options["held"].start()
    # The run's wall time: Claude Code's own duration_ms can fall short of it. Not counted: the group's teardown.
    wall_ms = round((timing.get("ended", time.monotonic()) - clock) * 1000)
    shutil.rmtree(scratch, ignore_errors=True)
    if graded is None:
        graded = Grade("stopped", f"the bench stopped before the check finished: {stopped!r}",
                       check_hash(task["dir"] / "check.py"))
    row = record(task, config, options, result,
                 {"started_at": started, "task_hash": asked, "wall_ms": wall_ms, "exit_code": code, "stderr": stderr, "stopped_by": stopped_by,
                  "unstarted": timing.get("unstarted"), "grade": graded._asdict(), "final_answer": final,
                  "router": routed, "agent_types": types, "transcript_spend": spent, "quality": extras,
                  "kept": kept and str(kept), "init": init, "agents_started": started_agents,
                  "agent_calls": calls,
                  "api_retries": api_retries(stdout),
                  "transcript_cost": priced, "transcripts": transcripts and str(transcripts),
                  "wakeup_wait_ms": waited})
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
    scratch, timing = Path(tempfile.mkdtemp(dir=runs_folder())), {}
    budget = min(WARM_BUDGET, options["budget"])

    def priced() -> float:
        cost = transcript_cost(session_dir(env))
        return budget if cost is None else cost
    try:
        (scratch / "work").mkdir()
        cmd, env = command(WARM_PROMPT, config, {**options, "budget": budget, "config_dir": str(scratch / "config"),
                                                 "scratch": str(scratch)}, dict(os.environ))
        try:
            stdout, stderr, code = run_claude(cmd, scratch / "work", env, min(WARM_TIMEOUT, options["timeout"]), timing)
        except subprocess.TimeoutExpired:
            return priced(), "timed out", None
        except BaseException as exc:
            exc.cost = 0.0 if timing.get("unstarted") else priced()  # paid for, so main still records it
            raise
        init, result = read_stream(stdout)[:2]
        cost = result.get("total_cost_usd")
        if not isinstance(cost, (int, float)):
            cost = priced()
        # One that its budget stopped after its answer has written the prefix, which on a cold cache can cost more than the budget.
        if result.get("subtype") != BUDGET_STOP and (code != 0 or result.get("is_error") or result.get("subtype") != "success"):
            said = (str(result.get("result") or "") or stderr).strip()[-200:]
            return cost, f"exit {code}, {result.get('subtype') or 'no result'}: {said}", refusal(
                {**result, "exit_code": code, "answer": result.get("result"), "stderr": stderr, "total_cost_usd": cost})
        if config.get("plugin") and init and not plugin_loaded(init):
            return cost, NO_RETRY["plugin_not_loaded"], "plugin_not_loaded"
        return cost, None, None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def put(path: Path, row: dict) -> None:
    """Appends a paid row to `path`, or prints it where the disk takes none, since nothing else would say what it cost."""
    try:
        rowfile.append(path, row)
    except OSError:
        print(f"can't write {path}. This was paid for and is on no record. Once there is room, put it in that file as one line, "
              "in place of any part of it that is there:\n" + json.dumps(rowfile.redact(row), sort_keys=True), file=sys.stderr)
        raise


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


def settings_mismatch(rows: list[dict], configs: dict[str, dict], model: str, timeout: int, budget: float,
                      tasks: set[str]) -> list[tuple[str, str, str, str]]:
    """Each (configuration, field, on record, now) where a row's settings differ from what its configuration would run
    with; the budget counts on `tasks` alone, the ones about to run."""
    return sorted({(r["config"], field, str(r[field]), str(want)) for r in rows
                   for field, want in arm_settings(configs[r["config"]], model, timeout, budget).items()
                   if r[field] != want and (field != "budget_usd" or r["task"] in tasks)})


def record(task: dict, config: dict, options: dict, result: dict, facts: dict) -> dict:
    """The row for one run, from Claude Code's result line and what the runner saw around the process."""
    models = {name: {k: usage.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens",
                                                "cacheCreationInputTokens", "costUSD", "costBasis")}
              for name, usage in (result.get("modelUsage") or {}).items()}
    # modelUsage counts subagents too; result.usage counts only the main loop.
    usage = result.get("modelUsage")
    cache = {field: sum(u.get(key) or 0 for u in usage.values() if isinstance(u, dict)) if isinstance(usage, dict) else None
             for field, key in (("cache_read_tokens", "cacheReadInputTokens"),
                                ("cache_write_tokens", "cacheCreationInputTokens"), ("fresh_input_tokens", "inputTokens"))}
    cost = result.get("total_cost_usd")
    router, code = facts["router"], facts["exit_code"]
    stderr = facts["stderr"][-300:] if code else ""
    unstarted = bool(facts.get("unstarted")) or never_started(facts.get("init") or {}, result, code is not None)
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
    # Which credential paid: with both ANTHROPIC_API_KEY and CLAUDE_CODE_OAUTH_TOKEN set, the key does.
    auth = (facts.get("init") or {}).get("apiKeySource")
    costs = spend_by_agent(facts["agent_types"], facts["transcript_spend"]) if facts.get("transcript_spend") else None
    return {
        "schema": rowfile.SCHEMA, "task": task["id"], "task_revision": task["revision"], "task_hash": facts.get("task_hash"),
        "class": task["class"],
        "config": config["id"],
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
        "other_plugins": other_plugins(facts["init"], config) if facts.get("init") else None,
        "agent_costs": costs,
        "agent_cost_gap_usd": cost_gap(costs, cost if known else None),
        **(facts.get("quality") or {}),
        "routed": routed_calls(router) if router else None,
        # The router leaves a fork on the session's model, so a fork is no call it should have routed.
        "router_silent": bool(config.get("plugin"))
        and (any(c.get("ran_on") and c.get("agent") != "fork" for c in facts.get("agent_calls") or [])
             or any(kind != "fork" for kind in (facts.get("agent_types") or {}).values()))
        and not router,
        "redos": router["redos"] if router else None, "router_told": router["told"] if router else None,
        "exit_code": code, "stopped_by": facts.get("stopped_by"), "subtype": result.get("subtype"),
        "is_error": result.get("is_error"),
        "api_error_status": result.get("api_error_status"), "api_retries": facts.get("api_retries"),
        "terminal_reason": result.get("terminal_reason"),
        "errors": result.get("errors"),
        # Without a cost from the result, the transcripts' list price, else the whole budget so totals never understate.
        "total_cost_usd": cost if known else priced if priced is not None else options["budget"],
        "cost_known": known, "cost_source": source,
        "duration_ms": result.get("duration_ms"), "duration_api_ms": result.get("duration_api_ms"),
        "wall_ms": facts["wall_ms"], "wakeup_wait_ms": facts.get("wakeup_wait_ms"),
        "num_turns": result.get("num_turns"),
        "models": models, "prices": {name: price(name) for name in models}, **cache,
        "agents_started": facts.get("agents_started") or {}, "agent_calls": facts.get("agent_calls") or [],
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
    API never got to the task, something other than the bench ended claude before its result, a router run's plugin didn't load, a router the arm doesn't have loaded too, or the
    arm's router logged nothing for a subagent that ran."""
    strays = [name for name in row.get("other_plugins") or [] if name.split("@")[0] == _plugin_name()]
    killed = row.get("exit_code") and not row.get("subtype") and not row.get("stopped_by")
    return (("no_start" if row.get("claude_started") is False else None) or refusal(row) or ("no_result" if killed else None)
            or ("plugin_not_loaded" if row.get("plugin_loaded") is False else None)
            or ("other_router" if strays else None) or ("router_silent" if row.get("router_silent") else None))


# Set-aside reasons that count toward one arm's own stop, whatever the other arms do between them.
ARM_STOP = ("api_rejected", "no_result", "plugin_not_loaded", "other_router", "router_silent")
# Set-aside reasons a pause can't fix; this many in a row stop the bench.
NO_RETRY = {"api_error": "the API refused the account", "api_rejected": "the API rejected the request", "no_start": "claude stopped before the session began",
            "no_result": "claude ended before its result, as when memory runs out",
            "plugin_not_loaded": "the plugin did not load",
            "other_router": "a copy of Model Router that the arm doesn't have loaded",
            "router_silent": "the router counted no call though a subagent ran"}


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
    """A signal that ends the runner, raised where it lands so the paid run's row is still written."""


# What ends the runner: `kill`, and a terminal window or an ssh session that closes.
ENDING = (signal.SIGTERM, signal.SIGHUP)


def _terminate(signum, frame):
    raise Terminated(signum)


class Held:
    """A signal that would end the runner, noted while a graded run's row isn't written yet, and raised once it is."""

    def __init__(self):
        self.had, self.noted = {}, None

    def start(self) -> None:
        for s in (signal.SIGINT, *ENDING):
            if s not in self.had and callable(signal.getsignal(s)):
                self.had[s] = signal.signal(s, self.note)

    def note(self, signum, frame) -> None:
        self.noted = signum

    def drop(self) -> int | None:
        """Puts the handlers back and gives the signal noted, if any."""
        for s, had in self.had.items():
            signal.signal(s, had)
        noted, self.had, self.noted = self.noted, {}, None
        return noted

    def end(self) -> None:
        noted = self.drop()
        if noted is not None:
            raise KeyboardInterrupt if noted == signal.SIGINT else Terminated(noted)


def main(argv: list[str] | None = None) -> int:
    before = {s: signal.getsignal(s) for s in ENDING}
    try:
        return _round(argv)
    except Terminated as exc:
        # Only a paid run carries a row, and one that was graded by then isn't cut short.
        cut = "; the run it cut short is on record with `stopped_by` `signal`" if (getattr(exc, "row", None) or {}).get("stopped_by") == "signal" else ""
        print(f"stopped: {signal.Signals(exc.args[0]).name}{cut}", file=sys.stderr)
        return 128 + exc.args[0]
    finally:
        # A caller in the same process, a test for one, gets back the handlers it had.
        for s, had in before.items():
            signal.signal(s, signal.SIG_DFL if had is None else had)


def _round(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tasks", nargs="+", help="task ids (default: all)")
    parser.add_argument("--configs", nargs="+", help="configuration ids (default: all)")
    parser.add_argument("--extra-configs", type=Path, help="a JSON file of configurations to add to the shipped ones; "
                        "--configs must then name the ones to run")
    parser.add_argument("--runs", type=_whole_above_zero, default=1, help="runs of each task under each configuration")
    parser.add_argument("--first-run", type=_whole_from_zero, default=0, help="number of the first run")
    parser.add_argument("--seed", type=int, help="the run order's shuffle seed (default: a random one, recorded)")
    parser.add_argument("--batch", help="the batch name every row records; processes started together share one")
    parser.add_argument("--model", default="sonnet", help="the session model of every configuration that sets none")
    parser.add_argument("--budget", type=_finite_above_zero, default=0.5, help="--max-budget-usd for each run")
    parser.add_argument("--max-total", type=_finite_above_zero, required=True,
                        help="stop before this process and what its --out has on record could pass this; processes side by "
                             "side each have a total of their own")
    parser.add_argument("--max-runs", type=_whole_above_zero, default=49,
                        help="the most runs this command may start")
    parser.add_argument("--timeout", type=_whole_above_zero, default=900, help="seconds before a run is killed")
    parser.add_argument("--claude", nargs="+", default=["claude"], help="the claude command as an argv prefix")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keep", type=Path, help="copy each run's scratch folder and transcripts here")
    parser.add_argument("--no-warm", dest="warm", action="store_false",
                        help="skip the one request per arm and model that fills the prompt cache first")
    args = parser.parse_args(argv)
    if not can_start(0, args.budget, args.max_total):
        parser.error(f"--max-total {args.max_total:g} is below twice --budget {args.budget:g}, so no run can start; "
                     f"use --max-total {2 * args.budget:g} or more")
    for s in ENDING:  # else Python exits on it at once, leaving claude running and the paid run unwritten
        if s == signal.SIGTERM or signal.getsignal(s) != signal.SIG_IGN:  # nohup ignores SIGHUP: the round goes on
            signal.signal(s, _terminate)

    every = load_tasks()
    tasks = [t for t in every if not args.tasks or t["id"] in args.tasks]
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
    try:
        version = subprocess.run([*claude, "--version"], capture_output=True, text=True).stdout.strip()
    except OSError as exc:
        parser.error(f"can't start --claude: {exc}")
    copies, writer, frozen_tasks = {patch_key({}): freeze_plugin()}, None, None
    try:
        # One copy per distinct patch; one that doesn't match exactly once stops the round before any run.
        for config in configs:
            if config.get("plugin") and patch_key(config) not in copies:
                try:
                    copies[patch_key(config)] = freeze_plugin(patch=config["patch"])
                except ValueError as exc:
                    parser.error(f"`{config['id']}`: {exc}")
        hashes = {c["id"]: copies[patch_key(c)][1] for c in configs if c.get("plugin")}
        frozen_tasks = Path(tempfile.mkdtemp(prefix="tasks-", dir=runs_folder()))  # there, since no run can read it and it holds the answers
        tasks = freeze_tasks(tasks, frozen_tasks)
        options = {"claude": claude, "model": args.model, "budget": args.budget, "timeout": args.timeout,
                   "frozen": copies, "claude_version": version, "commit": _git_head(),
                   "dirty": _git_dirty(), "managed": managed_settings(), "seed": seed, "batch": batch,
                   "keep": str(args.keep) if args.keep else None,
                   # Earlier rows and kept runs hold graded answers: the results folder holds transcripts/ and limited/.
                   "hidden": answer_paths(str(args.out.parent), args.keep and str(args.keep)),
                   "transcripts": str(args.out.parent / "transcripts" / args.out.stem)}
        print(f"batch {batch}, seed {seed}", file=sys.stderr)
        if options["dirty"]:  # a hard stop would break local test runs
            print("warning: bench/, plugins/ or tools/record.py has uncommitted changes or is in no Git checkout, and the page "
                  "gives no verdict on rows from uncommitted code (`bench_dirty`)", file=sys.stderr)
        limited = args.out.parent / "limited" / args.out.name
        # Neither is *.jsonl, so the page never reads them as runs.
        warm, side = (args.out.with_name(f"{args.out.name}.{name}") for name in ("warm", "other-credential"))
        # A run is paid for before its row is written, so every place a row or a kept run goes must take a write first.
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            writer = rowfile.lock(args.out)  # held to the end: a second process would pay for the same runs again
            for target in (args.out, limited, warm):
                target.parent.mkdir(parents=True, exist_ok=True)
                new = not target.exists()
                with target.open("a", encoding="utf-8"):
                    pass
                if new:  # an empty results file would read as a batch with no runs
                    target.unlink()
            if args.keep:
                args.keep.mkdir(parents=True, exist_ok=True)
        except BlockingIOError:
            parser.error(f"another process is writing {args.out}: wait until it has ended, or give this one its own --out")
        except OSError as exc:
            parser.error(f"can't write the results or --keep: {exc}")
        try:
            before, aside, elsewhere = (rowfile.read(path) if path.is_file() else []
                                        for path in (args.out, limited, side))
            warmed = [json.loads(line) for line in warm.read_text(encoding="utf-8").splitlines()
                      if line.strip()] if warm.is_file() else []
        except ValueError as exc:
            parser.error(f"can't read the rows already in the results: {exc}")
        # The same command after a stop goes on from there: a run on record is skipped, but not one the bench stopped
        # or one on an earlier revision of its task, which the page leaves out.
        revision = {t["id"]: t["revision"] for t in every}  # of all, since the rows of a file must fit each other whatever their task
        counted = [r for r in before if r["grade"]["verdict"] != "stopped"
                   and r["task_revision"] == revision.get(r["task"], r["task_revision"])]
        options["held"] = held = Held()

        def write(path: Path, row: dict) -> None:
            put(path, row)
            held.end()
        done = {(r["run"], r["task"], r["config"]) for r in counted}
        paid = set(rowfile.credentials(before))  # the credentials on record; a run's `auth` is known only after it runs
        spent, errors, streaks = sum(r["total_cost_usd"] for r in before + aside + elsewhere + warmed), 0, {}
        todo = [(n, task, config) for n, task, config in schedule(tasks, configs, args.runs, args.first_run, seed)
                if (n, task["id"], config["id"]) not in done]
        # The page gives no verdict over two Claude Code versions or two plugin builds, so a rerun mustn't mix them.
        versions = sorted({r["claude_version"] for r in counted} - {version})
        # Each row is read against its own configuration; a row of an arm this command doesn't run is left alone.
        ours = {c["id"]: c for c in configs}
        mine = [r for r in counted if r["config"] in ours]
        builds = sorted({r["plugin_hash"] for r in mine if r["plugin_hash"] not in (None, hashes.get(r["config"]))})
        named = {t["id"] for t in tasks}  # a task may have a budget of its own
        mixed = settings_mismatch(mine, ours, args.model, args.timeout, args.budget, named)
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
            commits = ", ".join(sorted({str(r["bench_commit"])[:7] for r in mine if r["plugin_hash"] in builds}))
            parser.error(f"{args.out} holds router runs that loaded plugin build {', '.join(builds)} (`plugin_hash`) "
                         f"and this process froze {', '.join(sorted({*hashes.values()}))}: plugins/model-router "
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
                    put(warm, {"batch": batch, "config": name, "model": model, "started_at": started,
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
                cold = "" if reason == "plugin_not_loaded" else (
                    ", so its first run would start on a cold prompt cache and the arms would not compare")
                print(f"stopped: the warm-up of {name} on {model} failed ({error}){cold}; this process recorded no run",
                      file=sys.stderr)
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
                        put(limited if reason else args.out, row)
                    held.drop()
                    raise
                row["run"] = run_index
                spent += row["total_cost_usd"]
                reason = filed_as(row, config, options)
                if reason is None:
                    break
                row["limited_reason"] = reason
                # Kept apart, outside results/*.jsonl, so the spend is on record but never a failed task.
                write(limited, row)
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
                write(side, row)
                names = ", ".join(f"`{name}`" for name in sorted(paid))
                print(f"stopped: this run paid with `{row['auth']}`, but {args.out} holds runs paid with {names} (`auth`), "
                      f"and their costs don't compare. The run's row went to {side} instead; pick a new --out", file=sys.stderr)
                return 2
            write(args.out, row)
            if row["auth"] is not None:
                paid.add(row["auth"])
            print(f"{task['id']} {config['id']} run {run_index}: passed={row['passed']} "
                  f"${row['total_cost_usd']:.4f} {time.time() - begin:.0f}s, total ${spent:.4f}")
            if row["grade"]["verdict"] == "broken":
                print(f"{task['id']}: its pass check broke ({row['grade']['reason']}); analyze sets this run aside",
                      file=sys.stderr)
        return 0
    finally:
        for folder in (*(Path(plugin).parent for plugin, _ in copies.values()), *filter(None, [frozen_tasks])):
            shutil.rmtree(folder, ignore_errors=True)
        if writer:
            writer.close()


# The scripts of the rounds on record know these by their old names.
_LIMIT_MESSAGE, _NETWORK_MESSAGE, _ACCOUNT_MESSAGE = LIMIT_MESSAGE, NETWORK_MESSAGE, ACCOUNT_MESSAGE
_uncopyable, _message_usd, _transcript_messages, _stamped = uncopyable, message_usd, transcript_messages, stamped


if __name__ == "__main__":
    sys.exit(main())
