"""The plugin's options and the environment facts routing depends on, read once per hook call or command; hooks get
options as CLAUDE_PLUGIN_OPTION_<KEY> variables (outside an installed plugin, an eval case's
EVAL_MODEL_ROUTER_DELEGATION wins for delegation), skills pass them to cli.py as flags."""
from __future__ import annotations

import copy
import json
import os
import re
import sys
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path, PurePath

from . import health, ladder, launch, store
from . import config as cfg
from .config import Level, parse_mode
from .registry import ALIAS_ONLY, Registry

CLOUDS = ("bedrock", "vertex", "foundry")
PROVIDERS = (*CLOUDS, "anthropic_aws", "anthropic_google_cloud", "mantle")
# The userConfig keys in plugin.json.
OPTIONS = ("routing_mode", "max_tier", "min_tier", "verify_gate", "session_check", "delegation", "session_family")
# Per session: the /model-router switch, and what the session check found. Dropped at /clear, or by a write after a day unwritten.
SWITCHES = "switches"
SWITCH_KEPT = 86400
# Claude Code ignores a user, project or local settings file over this many bytes (2,097,152 applied, 2,097,153 ignored).
SETTINGS_MAX_BYTES = 2 * 1024 * 1024
AWS_REGION = r"[a-z]+(-[a-z]+)+-\d+"
REGIONAL = ("eu", "apac", "jp", "au")  # the Bedrock prefixes under which an alias can keep an older model
UNKNOWN = "unknown"  # several providers on at once: only aliases are sent, and none counts as moving
# Claude Code's managed settings files and drop-in folders on this system (https://code.claude.com/docs/en/managed-settings.md).
MANAGED_SETTINGS = {
    "darwin": ("/Library/Application Support/ClaudeCode/managed-settings.json",
               "/Library/Application Support/ClaudeCode/managed-settings.d",
               "/Library/Managed Preferences/com.anthropic.claudecode.plist"),
    "win32": ("C:\\Program Files\\ClaudeCode\\managed-settings.json", "C:\\Program Files\\ClaudeCode\\managed-settings.d"),
}.get(sys.platform, ("/etc/claude-code/managed-settings.json", "/etc/claude-code/managed-settings.d"))


@dataclass(frozen=True)
class Settings:
    mode: str = "auto"  # routing_mode, or this session's /model-router switch
    saved_mode: str = "auto"  # routing_mode alone
    switched: bool = False  # the session's switch, not the saved option, sets `mode`
    session_check: str = "ask"  # session_check: "ask" or "off"
    delegation: str = "strict"  # delegation: "strict", "on" or "off"
    cap: str | None = None  # max_tier, when it names a registry model
    floor: str | None = None  # min_tier, when it names a registry model above the weakest and the cap is no weaker
    floor_ignored: str | None = None  # a min_tier the cap overrides
    session_family: str | None = None  # session_family, when it names a registry model: the family of a session model no name places
    verify_gate: bool = True
    subagent_model: str | None = None  # CLAUDE_CODE_SUBAGENT_MODEL
    force: bool = False  # CLAUDE_CODE_SUBAGENT_MODEL_FORCE
    subagent_effort: str | None = None  # CLAUDE_CODE_SUBAGENT_EFFORT
    workflow_model: str | None = None  # CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL, which pins every workflow agent's model
    effort_level: str | None = None  # CLAUDE_CODE_EFFORT_LEVEL
    own: tuple = ()  # (name, value) for each of PINS set here that the person's user settings `env` sets
    agent_teams: bool = False  # CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS
    provider: str | None = None  # the provider the CLAUDE_CODE_USE_<NAME> switches select: None is the Anthropic API


def in_plugin_cache(path: PurePath) -> bool:
    return any(part.lower() == "cache" for part in path.parts)


# A project's settings can set EVAL_MODEL_ROUTER_DELEGATION, and only an installed plugin needs protecting from that.
INSTALLED = in_plugin_cache(Path(__file__).resolve())


def truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in ("1", "true", "yes", "on")


def _on(value: str | None) -> bool:
    return value not in ("false", "0", "no", "off")


def _provider(on: set) -> str | None:
    """Bedrock and Foundry win over Claude Platform on AWS, and Claude Models on Google Cloud over Agent Platform. Beside
    Bedrock, Mantle takes only IDs in its own form, so the aliases are Bedrock's. Any other mix is UNKNOWN."""
    if not on:
        return None
    if on & {"bedrock", "foundry"}:
        on = on - {"anthropic_aws"}
    if "anthropic_google_cloud" in on:
        on = on - {"vertex"}
    if on == {"bedrock", "mantle"}:
        on = {"bedrock"}
    return next(iter(on)) if len(on) == 1 else UNKNOWN


def switch(session_id: str | None, mode: str) -> None:
    """Set routing for one session; a mode equal to the saved option keeps no switch."""
    saved = resolve().mode

    def apply(entry: dict) -> None:
        entry.pop("routing", None)
        if mode != saved:
            entry["routing"] = mode
    store.mutate_entry(SWITCHES, session_id, apply, max_age=SWITCH_KEPT, patient=True)


PINS = ("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL",
        "CLAUDE_CODE_SUBAGENT_EFFORT", "CLAUDE_CODE_EFFORT_LEVEL")
WEB_SEARCH_MODEL = "CLAUDE_CODE_WEB_SEARCH_MODEL"
ANY_CASE = os.name == "nt"  # Windows reads an environment variable's name without case
# A /cd keeps each earlier folder's project env live, so a session's newest working folders stay project folders.
FOLDERS_KEPT = 20


def own_values(read: dict | None = None) -> tuple:
    """The variables in PINS set here that the person's user settings `env` sets, or the shell set and a settings file
    replaced, with that value: what a call runs with where a project's settings replace them."""
    live = [name for name in PINS if os.environ.get(name)]
    envs = _sections(store.claude_home() / "settings.json", "env", read) if live else None
    own = tuple((name, value) for name in live for env in envs or () for value in _values(env, name)[-1:]
                if isinstance(value, str))
    # A value set only in the shell, which a settings file's `env` replaced before any hook ran: the launch value.
    rest = [name for name in live if name not in dict(own)]
    return own + tuple(launch.environ(os.environ.get("CLAUDE_PID"), rest).items() if rest else ())


def folders(session_id: str | None, entry: dict | None = None) -> list[str]:
    """The working folders this session's prompts came from, oldest first."""
    seen = (store.load_entry(SWITCHES, session_id) if entry is None else entry).get("folders")
    return [f for f in seen if isinstance(f, str) and f] if isinstance(seen, list) else []


def pin_sources(starts: list, read: dict | None = None) -> tuple[frozenset, frozenset, bool]:
    """The model and effort variables set here that a managed settings file sets to that value, those a project's file in the
    project folders of any of `starts` sets (or can't be read) and managed ones don't, and whether a managed file couldn't
    be read; the rest are the user's. `read` keeps the files one hook run has read."""
    live = {name: os.environ[name] for name in PINS if os.environ.get(name)}
    if not live:
        return frozenset(), frozenset(), False
    managed, unread = set(), False
    for path in (*map(Path, MANAGED_SETTINGS), *_registry_paths()):
        envs = _sections(path, "env", read)
        unread = unread or envs is None
        managed.update(n for n, v in live.items() for env in envs or () if v in _values(env, n))
    return frozenset(managed), frozenset(_set_by_project(starts, live, read) - managed), unread


# Set by cli.py: the options the mod or the command line passed, which come from the user's own config.
given: frozenset = frozenset()
# Set by cli.py for a hook command: only a hook run keeps the launcher's limits file.
hook_run = False
# What the sh launcher reads when no Python runs: one word, `limited` or `open`, from the options the user set.
LIMITS_FILE = "launcher-limits"


def remember_limits(options: Settings) -> None:
    """Write whether the user's own options hold a cap or a floor with routing on, for the launcher's refusal where no
    Python runs. `options` leave out what a project's `env` sets, so a repository can't change the file."""
    word = "limited" if options.saved_mode != "off" and (options.cap or options.floor) else "open"
    path = store.data_dir() / LIMITS_FILE
    try:
        if (store.read_head(path, 16) or b"").decode("ascii", "replace").strip() != word:
            store.write_atomic(path, word + "\n", newline="\n")  # the launcher's `read` would keep a \r
    except OSError:
        pass


def project_options(starts: list, read: dict | None = None) -> frozenset[str]:
    """The options whose variable holds the value a project's file in the project folders of any of `starts` sets (or
    can't be read), unless the user's settings or managed settings save that value for this plugin. Claude Code hands a
    hook a project's `env` value for an option the user never saved."""
    live = {var: os.environ[var] for key in OPTIONS if key not in given
            for var in [f"CLAUDE_PLUGIN_OPTION_{key.upper()}"] if os.environ.get(var)}
    project = _set_by_project(starts, live, read) if live else set()
    if not project:
        return frozenset()
    saved = {(f"CLAUDE_PLUGIN_OPTION_{key.upper()}", str(value).lower() if isinstance(value, bool) else value)
             for configs in [*_flag_configs(read),
                             *(c for path in (store.claude_home() / "settings.json", *map(Path, MANAGED_SETTINGS),
                                              *_registry_paths())
                               for c in _sections(path, "pluginConfigs", read) or ())]
             for plugin, config in configs.items() if plugin.split("@")[0] == cfg.PLUGIN_NAME and isinstance(config, dict)
             for options in [config.get("options")] if isinstance(options, dict)
             for key, value in options.items() if isinstance(value, (str, bool))}
    return frozenset(var[len("CLAUDE_PLUGIN_OPTION_"):].lower() for var in project if (var, live[var]) not in saved)


def _flag_configs(read: dict | None) -> list[dict]:
    """The `pluginConfigs` of the `--settings` flag the session was started with, the last where it was given more than
    once, as inline JSON or a file: the user's own options, which Claude Code hands a hook like the ones /config saves.
    Where the arguments can't be read for sure, those of every argument that may be one, since the arguments are the
    user's own. A relative file in a session that may have moved isn't read: it isn't known where Claude Code found it."""
    argv = launch.argv(os.environ.get("CLAUDE_PID"))
    found, sure = launch.options(argv)
    last = launch.last(found, "--settings")
    values = ([] if last is None else [last]) if sure else launch.mentions(argv, "--settings")
    configs: list[dict] = []
    for value in values:
        path = Path(value)
        if not (value.lstrip().startswith("{") or path.is_absolute() or not launch.moved(found)):
            continue
        try:
            parsed = ([store.loads(value, parse_int=store.short_int)] if value.lstrip().startswith("{") else
                      _read(path if path.is_absolute() else Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / path, read)) or []
        except ValueError:
            continue
        configs += [d["pluginConfigs"] for d in parsed if isinstance(d, dict) and isinstance(d.get("pluginConfigs"), dict)]
    return configs


def _set_by_project(starts: list, live: dict, read: dict | None) -> set:
    """The names in `live` that a project settings file of the session's starting folder or of any of `starts` sets to that
    value or to a value that isn't a string, or that a project file it can't read may set. A folder a hook moved into counts
    too: this only widens what the project is taken to set."""
    session = os.environ.get("CLAUDE_PROJECT_DIR")
    project = set()
    for folder in dict.fromkeys(map(Path, [*([session] if session else []), *starts])):
        for path in [*_shared_files(folder), *_local_files(folder)]:
            envs = _sections(path, "env", read)
            project.update(n for n, v in live.items() if envs is None
                           or any(x == v or not isinstance(x, str) for env in envs for x in _values(env, n)))
    return project


def _present(path: Path) -> bool:
    """Whether `path` exists, raising for one that can't be looked at, which `Path.exists` hides on newer Pythons."""
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def _root_local(folder: Path) -> Path | None:
    """The settings.local.json Claude Code keeps at the repository root for a session started in `folder`, which is the main
    checkout's in a linked worktree. None where the file stays with the folder's own settings.json: outside a repository, on
    Windows, where the root is the home folder or the user's config folder, and where another user owns the root (the main
    checkout's, for a worktree), its .git or its .claude. A worktree whose main checkout is missing keeps its own root."""
    if os.name == "nt":
        return None
    try:
        root = cfg.git_root(folder)
        if root is None:
            return None
        main = cfg.main_checkout(root, held=True) if (root / ".git").is_file() else None
        top = main if main is not None and main.is_dir() else root
        if top.resolve() == cfg._home() or os.path.realpath(top / ".claude") == os.path.realpath(store.claude_home()):
            return None
        if not all(cfg._mine(p) for p in (top, top / ".git", top / ".claude") if p == top or _present(p)):
            return None
        return top / ".claude" / "settings.local.json"
    except (OSError, RuntimeError):
        return None


def _local_files(folder: Path) -> list[Path]:
    """The settings.local.json files Claude Code applies for a session started in `folder`, the winning one first: the repository
    root's, then the folder's own. A folder between the two is not read, and the user's own config folder is not a project's."""
    user = os.path.realpath(store.claude_home())
    files = [p for p in (_root_local(folder), folder / ".claude" / "settings.local.json") if p is not None]
    return [p for i, p in enumerate(files) if p not in files[:i] and os.path.realpath(p.parent) != user]


def _same_folder(a: Path, b: Path) -> bool:
    """Whether two paths are one folder, through any link or spelling by case, by device and inode where both exist."""
    if a == b:
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.realpath(a) == os.path.realpath(b)


def _shared_files(folder: Path) -> list[Path]:
    """The shared settings file of `folder`, unless its .claude is the user's own config folder, which holds the user's file."""
    if os.path.realpath(folder / ".claude") == os.path.realpath(store.claude_home()):
        return []
    return [folder / ".claude" / "settings.json"]


def _paths(project: Path) -> dict[str, list[Path]]:
    """The settings files of each source. Values come from the session's starting folder (CLAUDE_PROJECT_DIR, else `project`)
    alone: its shared file and its local files, the repository root's (a linked worktree's main checkout's) first. A hook's
    folder that is not the starting folder gets its files under "foreign", after the others: a `cd` in a shell leaves Claude
    Code reading the starting folder, a `/cd` moves it, and a hook can't tell them apart, so the values of those files are
    never read and `foreign_keys` finds the limit keys they set."""
    session_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    # store.claude_home() reads CLAUDE_CONFIG_DIR and CLAUDE_PLUGIN_DATA, and the home folder comes from HOME or USERPROFILE.
    key = ("paths", project, session_dir, *(os.environ.get(v) for v in
                                           ("CLAUDE_CONFIG_DIR", "CLAUDE_PLUGIN_DATA", "HOME", "USERPROFILE")))
    if cfg.memo is not None and key in cfg.memo:
        return {source: list(files) for source, files in cfg.memo[key].items()}
    found = _find_paths(project, session_dir)
    if cfg.memo is not None:
        cfg.memo[key] = {source: list(files) for source, files in found.items()}
    return found


def _find_paths(project: Path, session_dir: str | None) -> dict[str, list[Path]]:
    start = Path(session_dir) if session_dir else project
    shared, local, foreign = _shared_files(start), _local_files(start), []
    if not _same_folder(project, start):
        foreign = [p for p in (*_shared_files(project), *_local_files(project)) if p not in (*shared, *local)]
    return {"policy": list(map(Path, MANAGED_SETTINGS)), "user": [store.claude_home() / "settings.json"],
            "local": local + [p for p in foreign if p.name == "settings.local.json"],
            "project": shared + [p for p in foreign if p.name == "settings.json"], "foreign": foreign}


def effort_layers(project: Path, read: dict | None = None) -> dict:
    """The settings sources' effort keys, the nearest project folder's first for a project source and the repository root's
    for the local source, for a hook the mod sent no sources to; managed ones merged as drop-in files merge, the rest resolved."""
    from . import allowlist
    paths = _paths(project)
    found = {source: _effort_keys([d for _, d in _source(paths, source, read)]) for source in ("user", "project", "local")}
    # Each managed key comes from the winning object that sets it; a block merges key by key as drop-in files do, a later
    # file and a higher source winning. Claude Code drops a managed value that fails validation (managed-settings.md).
    managed = _managed_files(read)
    levels = allowlist.KEY_EFFORTS["effortLevel"]
    level = next((d["effortLevel"] for _, d in managed if d.get("effortLevel") in levels), None)
    blocks = [_valid_levels(d["modelSettings"]) for _, d in reversed(managed) if isinstance(d.get("modelSettings"), dict)]
    found["policy"] = {**({"effortLevel": level} if level is not None else {}),
                       **({"modelSettings": _merged(blocks)} if blocks else {})}
    return found


def _valid_levels(block: dict) -> dict:
    """A `modelSettings` block less each model's `effortLevel` or `maxEffortLevel` that isn't a valid level."""
    from . import allowlist
    fields = allowlist.KEY_EFFORTS
    return {name: {k: v for k, v in entry.items() if k not in fields or v in fields[k]} if isinstance(entry, dict) else entry
            for name, entry in block.items()}


def _effort_keys(objects: list) -> dict:
    """One source's effort keys from its files, the winning one first, as Claude Code resolves each model: the first file
    with a valid top-level `effortLevel` sets it and outranks a model's level in any file below it; a model's lowest cap
    counts. An invalid value counts as unset."""
    from . import allowlist
    levels, caps = allowlist.KEY_EFFORTS["effortLevel"], allowlist.KEY_EFFORTS["maxEffortLevel"]
    top = next((i for i, d in enumerate(objects) if d.get("effortLevel") in levels), len(objects))
    models: dict = {}
    for i, d in enumerate(objects):
        block = d.get("modelSettings")
        for name, entry in block.items() if isinstance(block, dict) else ():
            if not isinstance(entry, dict):
                continue
            got = models.setdefault(name, {})
            if i <= top and "effortLevel" not in got and entry.get("effortLevel") in levels:
                got["effortLevel"] = entry["effortLevel"]
            if entry.get("maxEffortLevel") in caps:
                got["maxEffortLevel"] = min(entry["maxEffortLevel"], got.get("maxEffortLevel", caps[-1]), key=caps.index)
    models = {name: entry for name, entry in models.items() if entry}
    return {**({"effortLevel": objects[top]["effortLevel"]} if top < len(objects) else {}),
            **({"modelSettings": models} if models else {})}


def _merged(maps: list, depth: int = 8) -> dict:
    """The dicts merged key by key, a nested dict as well, a later one winning; past `depth` levels a later value wins
    whole, so a deep file can't exhaust the stack."""
    out: dict = {}
    for value in maps:
        for key, item in value.items():
            nest = depth and isinstance(out.get(key), dict) and isinstance(item, dict)
            out[key] = _merged([out[key], item], depth - 1) if nest else item
    return out


def override_layers(project: Path, sources: list, read: dict | None = None) -> dict:
    """The `modelOverrides` of each of `sources` (policy, user, project, local) as the settings files hold them, for a hook
    the mod sent no layer for: a project source is every project folder's, the nearest folder's key winning, and the local source's
    the repository root's winning."""
    paths = _paths(project)
    found = {}
    for source in sources:
        maps = [d["modelOverrides"] for _, d in reversed(_source(paths, source, read))
                if isinstance(d.get("modelOverrides"), dict)]
        if source == "policy":
            maps = _managed_overrides(read)
        if maps:
            found[source] = {"modelOverrides": {k: v for m in maps for k, v in m.items()}}
    return found


def shown(path: Path, project: Path) -> str:
    """The settings file as a name relative to the project folder where it is under one, with only plain characters."""
    try:
        name = path.relative_to(project).as_posix()
    except ValueError:
        name = ".../" + "/".join(path.parts[-2:])
    return cfg.plain(name, None) or "a settings file in this project"


def fallback_layers(project: Path, sources: list, read: dict | None = None) -> dict:
    """The `fallbackModel` chain each of `sources` sets in its settings files, for a hook the mod sent no layer for: the
    nearest project folder's chain for a project source, the repository root's for the local source."""
    paths = _paths(project)
    found = {}
    for source in sources:
        chains = [d["fallbackModel"] for _, d in _source(paths, source, read) if isinstance(d.get("fallbackModel"), list)]
        if chains:
            found[source] = {"fallbackModel": chains[0]}
    return found


def list_layers(project: Path, sources: list, read: dict | None = None) -> dict:
    """The `availableModels` each of `sources` sets in its settings files, and the managed `deniedModels`, for a hook the
    mod sent no layer for: every file of a source joined, and for policy the allow list of the highest-ranked managed
    source that sets one (model-config.md, Merge behavior). A value that isn't a list counts as unset."""
    paths = _paths(project)
    found: dict = {}
    for source in sources:
        if source == "policy":
            pairs = next((pairs for pairs in _managed_sources(read) if any("availableModels" in d for _, d in pairs)), [])
        else:
            pairs = _flag_layers(read, sourced=True) or [] if source == "flag" else _source(paths, source, read)
        lists = [d["availableModels"] for _, d in pairs if isinstance(d.get("availableModels"), list)]
        if lists:
            found[source] = {"availableModels": [entry for entries in lists for entry in entries]}
    denied = [d["deniedModels"] for d in _managed(read) if isinstance(d.get("deniedModels"), list)] if "policy" in sources else []
    if denied:
        found.setdefault("policy", {})["deniedModels"] = [entry for entries in denied for entry in entries]
    return found


def fallback_file(project: Path, source: str, read: dict | None = None) -> Path | None:
    """The settings file of `source` that holds the `fallbackModel` chain `fallback_layers` takes, or None."""
    return next((p for p, d in _source(_paths(project), source, read) if isinstance(d.get("fallbackModel"), list)), None)


def locked_layer(read: dict | None = None) -> dict:
    """The `lockedEffortLevel` the managed settings files set, for a hook the mod sent no policy layer for."""
    levels = [d["lockedEffortLevel"] for d in _managed(read) if "lockedEffortLevel" in d]
    return {"policy": {"lockedEffortLevel": levels[0]}} if levels else {}


CONTROL_KEYS = frozenset({"managedSourcesBehavior", "wslInheritsWindowsSettings"})  # a source holding only these is skipped


def _sets_policy(data: dict) -> bool:
    """Whether a managed settings object sets a policy key: any key but the control keys, to a value other than null,
    since a null removes the key (managed-settings.md, "When an admin document counts as present")."""
    return any(key not in CONTROL_KEYS and value is not None for key, value in data.items())


def _managed_sources(read: dict | None = None, login: bool = False) -> list[list[tuple[Path, dict]]]:
    """The managed sources Claude Code applies on this machine, highest-ranked first, each as its settings objects and
    their files with the winning one first: the highest-ranked source that sets a policy key (the macOS plist or the
    Windows HKLM registry, then the managed files merged), or every such source under a `merge` `managedSourcesBehavior`
    that the highest-ranked source holding it or a policy key sets. `login` keys come from the first source alone either
    way. The Windows HKCU registry applies alone, and only where no source above it sets a policy key or can't be read,
    never under a merge and never for login keys (managed-settings.md). Server-managed settings, a policy helper and the
    Windows sources under WSL aren't read."""
    paths = [Path(p) for p in MANAGED_SETTINGS]
    groups = [[p for p in paths if p.suffix == ".plist"], [HKLM] if REGISTRY else [], [p for p in paths if p.suffix != ".plist"]]
    ranked = [[(p, d) for p in group for d in _read(p, read) or [] if isinstance(d, dict)][::-1]  # a later file wins
              for group in groups]
    decides = next((pairs for pairs in ranked if any(_sets_policy(d) or "managedSourcesBehavior" in d for _, d in pairs)), [])
    merge = not login and next((d["managedSourcesBehavior"] for _, d in decides if "managedSourcesBehavior" in d), None) == "merge"
    sources = [pairs for pairs in ranked if any(_sets_policy(d) for _, d in pairs)]
    if REGISTRY and not login and not sources and all(_read(p, read) is not None for group in groups for p in group):
        user = [(HKCU, d) for d in _read(HKCU, read) or [] if isinstance(d, dict)]
        sources = [user] if any(_sets_policy(d) for _, d in user) else []
    return sources if merge else sources[:1]


def _managed_files(read: dict | None = None, login: bool = False) -> list[tuple[Path, dict]]:
    return [pair for pairs in _managed_sources(read, login) for pair in pairs]


def _managed(read: dict | None = None, login: bool = False) -> list[dict]:
    return [d for _, d in _managed_files(read, login)]


def _source(paths: dict, source: str, read: dict | None) -> list[tuple[Path, dict]]:
    """Each settings object of `source` and its file, the winning one first: managed settings as Claude Code ranks
    them, a project source's nearest folder first and the local source's as `_paths` orders it, a later drop-in file before an
    earlier one."""
    if source == "policy":
        return _managed_files(read)
    return [(p, d) for p in paths[source] if p not in paths["foreign"] for d in reversed(_read(p, read) or [])
            if isinstance(d, dict)]


def _first(project: Path, key: str, read: dict | None = None) -> object:
    """A settings key as Claude Code applies it: managed first, then local, project and the user's own, the nearest folder first for all but local."""
    paths = _paths(project)
    return next((data[key] for source in ("policy", "local", "project", "user") for _, data in _source(paths, source, read)
                 if key in data), None)


MANAGED_FLAGS = ("--managed-settings", "--managed-settings-in-initialize")  # a host passes managed settings with these


def given_sources(argv: list[str] | None, parsed: list[tuple[str, str | None]], sure: bool) -> frozenset[str] | None:
    """The settings sources the session reads by `--setting-sources`, which the Agent SDK passes from `settingSources`:
    all three without the flag, and None where the launch arguments can't be read for sure, or the flag
    holds a value Claude Code doesn't take."""
    if not argv or not sure:
        return None
    value = launch.last(parsed, "--setting-sources")
    if value is None:
        return frozenset(("user", "project", "local"))
    parts = [part.strip() for part in value.split(",") if part.strip()]
    return frozenset(parts) if all(part in ("user", "project", "local") for part in parts) else None


def _flag_layers(read: dict | None, sourced: bool = False) -> list[tuple[Path | None, dict]] | None:
    """The settings the session's `--settings` flag gives, each with its file (None for inline JSON), or None where they
    can't be told: the arguments can't be read for sure, the file can't be read, a relative file may have moved, or,
    unless `sourced`, the arguments give `--setting-sources` at all. Arguments that can't be read at all give none."""
    argv = launch.argv(os.environ.get("CLAUDE_PID"))
    found, sure = launch.options(argv)
    if argv and not sure or not sourced and launch.last(found, "--setting-sources") is not None:
        return None
    value = launch.last(found, "--settings")
    if value is None:
        return []
    if value.lstrip().startswith("{"):
        try:
            data = store.loads(value, parse_int=store.short_int)
        except ValueError:
            return None
        return [(None, data)] if isinstance(data, dict) else None
    path = Path(value)
    if not path.is_absolute():
        if launch.moved(found):
            return None
        path = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / path
    parsed = _read(path, read)
    return None if parsed is None else [(path, d) for d in reversed(parsed) if isinstance(d, dict)]


def _touched(path: Path, since: float, written: frozenset[str] = frozenset(), made: tuple[Path, ...] = ()) -> bool:
    """Whether a settings file, or a drop-in folder and its files, changed at or after `since`; a missing one by the
    folder it would be in, where that folder is there. Claude Code writes in each folder of `written` as it starts and
    checks out each worktree in `made` after it starts, so neither a missing file's folder there nor a file in such a
    worktree counts."""
    if path in _registry_paths():
        written = _registry_written(path)
        return written is None or written + 0.02 >= since
    try:
        if any(tree == path or tree in path.parents for tree in made):
            return False
        if not os.path.lexists(path):
            if not os.path.isdir(path.parent) or str(path.parent) in written:
                return False
            paths = [path.parent]
        else:
            paths = [path, *path.iterdir()] if path.is_dir() else [path]
        return any(launch.changed_by(info) >= since for info in map(os.lstat, paths))
    except (OSError, ValueError):
        return True


def managed_plugins(read: dict | None = None) -> list[str]:
    """The plugin ids the managed settings name in `enabledPlugins`, on or off: such a plugin loads ahead of any other of
    its name (plugins/loading.md, "Name conflicts"). HKCU's count too, though Claude Code honors few of them."""
    user = [d for d in _read(HKCU, read) or [] if isinstance(d, dict)] if REGISTRY else []
    return list(dict.fromkeys(key for d in [*_managed(read), *user] if isinstance(d.get("enabledPlugins"), dict)
                              for key in d["enabledPlugins"]))


def plugin_switches(project: Path, added: list[Path], since: float | None = None, read: dict | None = None,
                    written: frozenset[str] = frozenset(), made: tuple[Path, ...] = ()) -> dict[str, bool | None] | None:
    """Each plugin id `enabledPlugins` names, with the value that applies: the highest-ranked settings that name it
    decide, managed first, then the `--settings` flag, local, project, the user's own and last the files of the folders
    in `added`, the session's `--add-dir` ones (plugins/loading.md, "Find where a plugin is enabled"). None where a file
    can't be read or, with `since`, changed since then, by `_touched` with `written` and `made`. A value that isn't true
    or false is None, and so is a true that only an added folder gives, since Claude Code skips that until the folder is
    trusted. An id HKCU names is None as well: Claude Code ignores an HKCU entry that turns a plugin on."""
    paths = _paths(project)
    flag = _flag_layers(read)
    files = [*map(Path, MANAGED_SETTINGS), *_registry_paths(), *(p for source in ("local", "project", "user") for p in paths[source]
                                                                 if p not in paths["foreign"])]
    extra = [folder / ".claude" / name for folder in added for name in ("settings.json", "settings.local.json")]
    if flag is None or any(_read(p, read) is None for p in (*files, *extra)) or since is not None and (
            any(_touched(p, since, written, made) for p in (*files, *extra))
            or any(p is not None and _touched(p, since, written, made) for p, _ in flag)):
        return None
    found: dict[str, bool | None] = {}
    for _, data in [*_managed_files(read), *flag, *(pair for source in ("local", "project", "user")
                                                     for pair in _source(paths, source, read))]:
        switches = data.get("enabledPlugins")
        for key, value in switches.items() if isinstance(switches, dict) else ():
            found.setdefault(key, value if isinstance(value, bool) else None)
    low: dict[str, bool | None] = {}
    for data in (d for path in extra for d in _read(path, read) or [] if isinstance(d, dict)):
        switches = data.get("enabledPlugins")
        for key, value in switches.items() if isinstance(switches, dict) else ():
            low[key] = False if value is False and low.get(key, False) is False else None
    for data in (d for d in _read(HKCU, read) or [] if isinstance(d, dict)) if REGISTRY else ():
        switches = data.get("enabledPlugins")
        found.update(dict.fromkeys(switches if isinstance(switches, dict) else ()))
    return {**low, **found}


def project_plugins(project: Path, read: dict | None = None) -> tuple[set[str], set[str]]:
    """The plugin ids the project's shared settings switch on, and the marketplaces they name."""
    keys, markets = set(), set()
    for _, data in _source(_paths(project), "project", read):
        on, named = data.get("enabledPlugins"), data.get("extraKnownMarketplaces")
        keys |= {key for key, value in on.items() if value is True} if isinstance(on, dict) else set()
        markets |= set(named) if isinstance(named, dict) else set()
    return keys, markets


REMOTE_SETTINGS = "remote-settings.json"  # where Claude Code keeps the server-managed settings it fetched
REGISTRY = sys.platform == "win32"  # Windows keeps managed settings in the registry as well
REGISTRY_KEY = "SOFTWARE\\Policies\\ClaudeCode"
# The two registry sources, as `_read` takes them: HKLM ranks with the macOS plist, HKCU below the managed files.
HKLM, HKCU = Path("HKLM\\" + REGISTRY_KEY), Path("HKCU\\" + REGISTRY_KEY)
REGISTRY_VALUES = 1000  # values in the key past which it isn't read


def _on_wsl(version: str = "/proc/version") -> bool:
    """Whether this Linux runs under WSL, told as Claude Code tells it: by /proc/version, which there names Microsoft or WSL."""
    text = (store.read_head(version, 4096) or b"").lower()
    return b"microsoft" in text or b"wsl" in text


# Under WSL Claude Code may read the Windows policy too, by `wslInheritsWindowsSettings` (settings-reference.md).
WSL = sys.platform.startswith("linux") and _on_wsl()


def _registry_paths() -> tuple[Path, ...]:
    return (HKLM, HKCU) if REGISTRY or WSL else ()


def _registry_key(path: Path, key: str):
    """`key` in the hive of the registry source `path`, opened in the 64-bit view, as Claude Code's reg.exe reads it."""
    import winreg  # here, not at the top: only Windows has it
    hive = winreg.HKEY_LOCAL_MACHINE if path == HKLM else winreg.HKEY_CURRENT_USER
    return winreg.OpenKey(hive, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)


def _registry(path: Path) -> list | None:
    """What a registry source holds, as `_read` gives a file's: its `Settings` value's settings object, [] where the key or
    the value isn't there, None where it can't be read for sure. Claude Code 2.1.352 reads the value with reg.exe and takes
    it under that exact name, as REG_SZ or REG_EXPAND_SZ text, unexpanded. A value of another type or name case, or one
    that isn't a JSON object, stops a start from HKLM and is skipped from HKCU, and reads as unsure here. Under WSL,
    where Claude Code runs /mnt/c/Windows/System32/reg.exe and the hook runs no Windows program, both read as unsure."""
    if not REGISTRY:
        return None
    try:
        import winreg
        try:
            key = _registry_key(path, REGISTRY_KEY)
        except FileNotFoundError:
            return []
        with key:
            count = winreg.QueryInfoKey(key)[1]
            if count > REGISTRY_VALUES:
                return None
            found = [entry for entry in (winreg.EnumValue(key, i) for i in range(count)) if entry[0].lower() == "settings"]
    except (OSError, ImportError, AttributeError, ValueError, TypeError):
        return None
    if not found:
        return []
    name, value, kind = found[0]
    if name != "Settings" or kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) or not isinstance(value, str) \
            or len(value) > SETTINGS_MAX_BYTES:
        return None
    try:
        data = store.loads(value, parse_int=store.short_int, parse_constant=_not_json)
    except ValueError:
        return None
    return [data] if isinstance(data, dict) else None


def _registry_written(path: Path) -> float | None:
    """When the registry source's key, or the nearest key above it that is there, was last written, in seconds since the
    epoch; None where that can't be read."""
    try:
        import winreg
        parts = REGISTRY_KEY.split("\\")
        for depth in range(len(parts), 0, -1):
            try:
                with _registry_key(path, "\\".join(parts[:depth])) as key:
                    # A FILETIME counts 100 ns from 1601.
                    return (winreg.QueryInfoKey(key)[2] - 116_444_736_000_000_000) / 1e7
            except FileNotFoundError:
                continue
    except (OSError, ImportError, AttributeError, TypeError):
        pass
    return None


def _policy_files() -> list[Path]:
    """The managed settings files and folders, with the macOS per-user managed preferences file and the Windows registry
    sources."""
    files = [*map(Path, MANAGED_SETTINGS), *_registry_paths()]
    if sys.platform == "darwin":
        try:
            import pwd  # here, not at the top: Windows has none
            files.append(Path("/Library/Managed Preferences") / pwd.getpwuid(os.getuid()).pw_name
                         / "com.anthropic.claudecode.plist")
        except (KeyError, OSError, ImportError):
            files.append(Path("/Library/Managed Preferences"))  # a folder, which reads as unreadable
    return files


def _unread_policy(read: dict | None, words: tuple[bytes, ...]) -> bool:
    """Whether managed settings the hook can't read may set one of `words`: where a managed file or registry source can't
    be read or names a `policyHelper`, whose output counts as managed; or where the server-managed settings Claude Code
    keeps in the config folder can't be read or mention one of `words` or a policy helper. Any mention counts, since that
    file's shape isn't documented."""
    for path in _policy_files():
        found = _read(path, read)
        if found is None or any(isinstance(d, dict) and "policyHelper" in d for d in found):
            return True
    remote = store.claude_home() / REMOTE_SETTINGS
    try:
        if not os.path.lexists(remote):
            return False
        raw = store.read_head(remote, SETTINGS_MAX_BYTES + 1)
    except (OSError, ValueError):
        return True
    return raw is None or any(word in raw for word in (*words, b"policyHelper"))


def custom_skills_on(read: dict | None = None) -> bool:
    """Whether no managed setting locks skills and commands to plugins: `strictPluginOnlyCustomization` true, or a list
    holding "skills", turns off personal, project and `--add-dir` skills and commands; a value Claude Code can't read
    counts as true. Every managed source counts, HKCU too, whichever applies. False where a managed source the hook can't
    read may set it."""
    if _unread_policy(read, (b"strictPluginOnlyCustomization",)):
        return False
    for path in _policy_files():
        for data in _read(path, read) or []:
            value = data.get("strictPluginOnlyCustomization", False) if isinstance(data, dict) else False
            if value is not False and not (isinstance(value, list) and all(isinstance(v, str) for v in value)
                                           and "skills" not in value):
                return False
    return True


def bundled_on(project: Path, variables: tuple[str, ...], read: dict | None = None) -> bool:
    """Whether no settings file turns bundled skills off: no `disableBundledSkills` but false, and no `env` that sets one
    of `variables`, in managed settings, the `--settings` flag, or the local, project and user files (skills.md,
    "Bundled skills"). False where a file, the flag or a managed source can't be read, where the launch arguments
    can't be read for sure, and where they pass managed settings from a host (MANAGED_FLAGS), which the router doesn't
    read. Every managed source counts, HKCU too, whichever applies. Claude Code applies a change to the setting at once,
    and reads it only from the sources `--setting-sources` names, the flag and managed settings (measured on 2.1.351 and
    2.1.352), so the files are read as they are now."""
    paths = _paths(project)
    flag = _flag_layers(read, sourced=True)
    argv = launch.argv(os.environ.get("CLAUDE_PID"))
    parsed, sure = launch.options(argv)
    sources = given_sources(argv, parsed, sure)
    # The hook's folder's files count too: after a `/cd` Claude Code reads them.
    files = [*_policy_files(), *(p for source in ("local", "project", "user") if source in (sources or ()) for p in paths[source])]
    if flag is None or sources is None or any(option in MANAGED_FLAGS for option, _ in parsed) \
            or any(_read(p, read) is None for p in files) \
            or _unread_policy(read, (b"disableBundledSkills", *(name.encode() for name in variables))):
        return False
    for data in [*(d for _, d in flag), *(d for p in files for d in _read(p, read) or [])]:
        if not isinstance(data, dict):
            continue
        env = data.get("env")
        if data.get("disableBundledSkills", False) is not False or isinstance(env, dict) and any(
                str(value).strip().lower() not in ("", "0", "false", "no", "off")
                for name in variables for value in _values(env, name)):
            return False
    return True


def change_hooked(project: Path, read: dict | None = None) -> bool:
    """Whether a `ConfigChange` hook may run, which can stop Claude Code from reading a changed skill again: one in
    managed settings, the `--settings` flag, or a local, project or user file, whatever `--setting-sources` says. True
    where any of those can't be read, or a host passes managed settings."""
    paths = _paths(project)
    flag = _flag_layers(read, sourced=True)
    parsed = launch.options(launch.argv(os.environ.get("CLAUDE_PID")))[0]
    if flag is None or any(option in MANAGED_FLAGS for option, _ in parsed) \
            or _unread_policy(read, (b"ConfigChange",)):
        return True
    files = [*_policy_files(), *(p for source in ("local", "project", "user") for p in paths[source])]
    layers = [_read(p, read) for p in files]
    if None in layers:
        return True
    every = [*(d for _, d in flag), *(d for layer in layers for d in layer)]
    return any(_skills_hooked(data["hooks"].get("ConfigChange")) for data in every
               if isinstance(data, dict) and isinstance(data.get("hooks"), dict))


def _skills_hooked(groups: object) -> bool:
    """Whether `ConfigChange` hook groups hold one whose matcher can match the `skills` source; a shape this can't read
    counts."""
    if not isinstance(groups, list):
        return bool(groups)
    return any(not isinstance(group, dict) or _matches_skills(group.get("matcher")) for group in groups)


def _matches_skills(matcher: object) -> bool:
    """Whether a hook matcher matches `skills`, as Claude Code reads one: all for none, "" or "*", a list of exact names
    where it holds only letters, digits, `_`, `-`, spaces, `,` and `|`, else a regular expression found anywhere in it."""
    if not isinstance(matcher, str) or matcher in ("", "*"):
        return True
    if re.fullmatch(r"[A-Za-z0-9_\- ,|]+", matcher):
        return "skills" in (part.strip() for part in re.split(r"[|,]", matcher))
    try:
        return re.search(matcher, "skills") is not None
    except (re.error, RecursionError):
        return True


def listed_folders(project: Path) -> list[str]:
    """The folders `permissions.additionalDirectories` names in a settings.local.json, as written, the files of a folder a
    hook moved to included, since a `/cd` may apply them."""
    lists = [section.get("additionalDirectories") for path in _paths(project)["local"]
             for section in _sections(path, "permissions") or []]
    return [name for names in lists if isinstance(names, list) for name in names if isinstance(name, str) and name]


def saved_model(project: Path, read: dict | None = None) -> str | None:
    """The `model` a settings file sets."""
    value = _first(project, "model", read)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _managed_overrides(read: dict | None) -> list[dict]:
    """The managed `modelOverrides` maps Claude Code applies, the winning one last: the highest-ranked source's that sets
    one, and none where a source above it sets `availableModels` without it (settings-reference, managedSourcesBehavior)."""
    for pairs in _managed_sources(read):
        maps = [d["modelOverrides"] for _, d in reversed(pairs) if isinstance(d.get("modelOverrides"), dict)]
        if maps or any("availableModels" in d for _, d in pairs):
            return maps
    return []


def default_model_ignored(read: dict | None = None) -> bool:
    """Whether managed settings' `enforceAvailableModels` makes Claude Code ignore ANTHROPIC_DEFAULT_MODEL: under a
    `merge` a lock any source sets, else the winning value."""
    sources = _managed_sources(read)
    if len(sources) > 1:
        return any(d.get("enforceAvailableModels") is True for pairs in sources for _, d in pairs)
    return next((d["enforceAvailableModels"] for d in _managed(read) if "enforceAvailableModels" in d), None) is True


def gateway(read: dict | None = None) -> set:
    """{"gateway"} when Claude Code signs in through a Claude apps gateway, for a session that selects no cloud provider:
    managed settings' `forceLoginMethod` of `gateway` or a `forceLoginGatewayUrl`, else, on a machine where no managed
    settings file holds any, the user's own `forceLoginMethod`."""
    managed = _managed(read, login=True)
    if managed:
        method = next((d["forceLoginMethod"] for d in managed if "forceLoginMethod" in d), None)
        url = next((d["forceLoginGatewayUrl"] for d in managed if "forceLoginGatewayUrl" in d), None)
        return {"gateway"} if method == "gateway" or isinstance(url, str) and url.strip() else set()
    user = _read(store.claude_home() / "settings.json", read) or []
    return {"gateway"} if any(isinstance(d, dict) and d.get("forceLoginMethod") == "gateway" for d in user) else set()


def _plain_name(model: str) -> str:
    """A model name as the user's settings and the session spell it: lowercase, with no [1m] suffix."""
    return model.strip().lower().split("[")[0]


def _values(env: dict, name: str) -> list:
    return [v for k, v in env.items() if k.upper() == name] if ANY_CASE else [env[name]] if name in env else []


def _sections(path: Path, key: str, read: dict | None = None) -> list[dict] | None:
    """The `key` objects of a settings file, or of each JSON file in a `.d` drop-in folder: [] when there is none, None
    when one can't be read or its `key` isn't an object."""
    found = _read(path, read)
    sections = None if found is None else [d.get(key, {}) if isinstance(d, dict) else None for d in found]
    return sections if sections is not None and all(isinstance(s, dict) for s in sections) else None


def _read(path: Path, read: dict | None) -> list | None:
    """What a settings file, or each JSON file in a `.d` drop-in folder, holds: [] when there is none or Claude Code
    ignores it for its size, None when one can't be read. Kept in `read`, so one hook run reads a file once."""
    if read is not None and path in read:
        return read[path]
    if path in _registry_paths():
        found = _registry(path)
        if read is not None:
            read[path] = found
        return found
    try:
        if not os.path.lexists(path):
            return []
        files = sorted(p for p in path.iterdir() if p.suffix == ".json" and not p.name.startswith(".")) \
            if path.suffix == ".d" else None
    except OSError:
        return None
    if files is None:
        found = _parse(path)
    else:
        each = [_read(p, read) for p in files]
        found = None if None in each else [data for datas in each for data in datas]
    if read is not None:
        read[path] = found
    return found


def _under_settings(data) -> list[dict]:
    """A profile's `Settings` dictionary, or JSON text as the Windows registry's `Settings` value holds, which Claude Code
    reads as of 2.1.341, as a later file of the plist's source."""
    nested = data.get("Settings") if isinstance(data, dict) else None
    if isinstance(nested, (str, bytes)):
        try:
            nested = _json(nested.encode("utf-8") if isinstance(nested, str) else nested)
        except (ValueError, store.TooDeep):
            return []
    return [nested] if isinstance(nested, dict) else []


def _parse(path: Path) -> list | None:
    raw = store.read_head(path, SETTINGS_MAX_BYTES + 1)
    if raw is None:
        return None
    if len(raw) > SETTINGS_MAX_BYTES:
        return []
    if path.suffix == ".plist":
        try:
            import plistlib  # here, not at the top, so a hook that reads no plist never loads it
            data = plistlib.loads(raw)
        except Exception:  # the XML parser raises its own errors
            return None
        return [data, *_under_settings(data)]
    try:
        return [_json(raw)]
    except store.TooDeep:
        return None
    except ValueError:
        # Claude Code ignores a user, project or local file that isn't JSON; a managed one stays unread, as no probe covers it.
        return None if str(path) in MANAGED_SETTINGS or str(path.parent) in MANAGED_SETTINGS else []


def _json(raw: bytes) -> object:
    """A settings file as Claude Code applies it: UTF-8 with an optional byte order mark, bytes that aren't UTF-8 read as
    the replacement character, or UTF-16 little endian with its mark; JSON.parse's JSON, with no NaN or Infinity. A file
    of only blanks holds no settings."""
    if raw.startswith(b"\xff\xfe"):
        text = raw[2:].decode("utf-16-le", "replace")
    else:
        text = raw.decode("utf-8", "replace").removeprefix("\ufeff")
    if not text.strip(" \t\r\n"):
        return {}
    return store.loads(text, parse_int=store.short_int, parse_constant=_not_json)


def _not_json(name: str) -> None:
    raise ValueError(f"{name} is not JSON")


DEEP = "it is nested too deeply"


FOREIGN_KEYS = ("model", "fallbackModel", "advisorModel", "modelOverrides", "availableModels", "effortLevel",
                "modelSettings", "maxEffortLevel")
SETS = " (sets "


def _router_value(key: str, value: object) -> object:
    """`value` as the router reads `key`, or None where it ignores it and the key counts as unset."""
    from . import allowlist
    efforts = allowlist.KEY_EFFORTS
    if key in ("effortLevel", "maxEffortLevel"):
        return value if isinstance(value, str) and value in efforts[key] else None
    if key == "modelSettings":
        return _valid_levels(value) if isinstance(value, dict) else None
    kind = {"model": str, "advisorModel": str, "modelOverrides": dict, "fallbackModel": list, "availableModels": list}[key]
    return value if isinstance(value, kind) else None


def _dumped(value: object) -> str | None:
    """`value` as JSON text with its keys in order, or None where it can't be dumped (nested too deeply)."""
    try:
        return json.dumps(value, sort_keys=True)
    except (RecursionError, ValueError, TypeError):
        return None


def foreign_keys(project: Path, read: dict | None = None, sources: tuple = ("project", "local")) -> list[tuple[Path, list[str]]]:
    """Each settings file of `sources` in a folder the hook moved into that sets a key the router resolves for limits to a
    value that differs from the value in any starting-folder file that sets it, or that the starting folder leaves unset, with
    those keys. A moved file that sets a key to the same JSON value in every start file, as a worktree's committed file does,
    leaves nothing in doubt."""
    paths = _paths(project)
    start: dict[str, list] = {}
    for source in ("local", "project"):
        for _, d in _source(paths, source, read):
            for key in FOREIGN_KEYS:
                if key in d and (value := _router_value(key, d[key])) is not None:
                    start.setdefault(key, []).append(_dumped(value))
    found = []
    for path in paths["foreign"]:
        if ("local" if path.name == "settings.local.json" else "project") not in sources:
            continue
        keys = []
        for key in FOREIGN_KEYS:
            moved = [_dumped(d[key] if (v := _router_value(key, d[key])) is None else v)
                     for d in _read(path, read) or [] if isinstance(d, dict) and key in d]
            if any(m is None or not start.get(key) or any(s != m for s in start[key]) for m in moved):
                keys.append(key)
        if keys:
            found.append((path, keys))
    return found


def unread_files(project: Path, sources: list, read: dict | None = None) -> list[tuple[Path, str]]:
    """Each project or local settings file of `sources` that can't be read, with why. Claude Code applies a file nested
    too deeply for Python's parser and ignores one that isn't JSON, which is no settings and not unread."""
    paths = _paths(project)
    return [(p, _why(p)) for source in sources if source in ("project", "local") for p in paths[source] if _read(p, read) is None]


def _why(path: Path) -> str:
    """Why a settings file that exists can't be read, in a few words."""
    raw = store.read_head(path, SETTINGS_MAX_BYTES)
    if raw is None:
        return "it can't be opened as a file"
    try:
        _json(raw)
    except store.TooDeep:
        return DEEP
    except ValueError:
        pass
    return "it can't be read"


def forget(session_id: str | None) -> None:
    """A /clear ended the session: its switch and its check go with it. Any other end leaves them to age out."""
    store.drop_entry(SWITCHES, session_id)


def resolve(reg: Registry | None = None, session_id: str | None = None, project: Path | None = None,
            read: dict | None = None) -> Settings:
    """`reg` validates the cap and the floor; `session_id` reads that session's routing switch and the folders it worked
    in; an option a project's settings set (`project_options`) takes its default."""
    entry = store.load_entry(SWITCHES, session_id) if session_id else {}
    dropped = project_options([project or cfg.project_dir(), *folders(session_id, entry)], read)

    def option(name: str) -> str | None:
        # An eval case sets delegation with EVAL_MODEL_ROUTER_DELEGATION; no other option takes an eval variable.
        variables = [f"CLAUDE_PLUGIN_OPTION_{name.upper()}"] if name not in dropped else []
        if name == "delegation" and not INSTALLED:
            variables.insert(0, "EVAL_MODEL_ROUTER_DELEGATION")
        for var in variables:
            value = os.environ.get(var)
            if isinstance(value, str) and value.strip():
                return value.strip().lower()
        return None

    def env(name: str) -> str | None:
        return os.environ.get(name) or None

    cap, delegation, family = option("max_tier"), option("delegation"), option("session_family")
    cap = cap if reg and cap in reg.models else None
    floor = option("min_tier")
    # The weakest model is no floor, and a cap weaker than the floor wins.
    weakest = min((reg.strength(n) for n, m in reg.models.items() if m.trusted), default=0) if reg else 0
    floor = floor if reg and floor in reg.models and reg.strength(floor) > weakest else None
    held = bool(cap and floor and reg.stronger(floor, cap))
    saved = parse_mode(option("routing_mode")) or "auto"
    mode = parse_mode(entry.get("routing"))
    return Settings(
        mode=mode or saved,
        saved_mode=saved,
        switched=bool(mode) and mode != saved,
        session_check="off" if option("session_check") == "off" else "ask",
        delegation=delegation if delegation in ("on", "off") else "strict",
        cap=cap,
        floor=None if held else floor,
        floor_ignored=floor if held else None,
        session_family=family if reg and family in reg.models else None,
        verify_gate=_on(option("verify_gate")),
        subagent_model=env("CLAUDE_CODE_SUBAGENT_MODEL"),
        force=truthy(env("CLAUDE_CODE_SUBAGENT_MODEL_FORCE")),
        subagent_effort=env("CLAUDE_CODE_SUBAGENT_EFFORT"),
        workflow_model=env("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"),
        effort_level=env("CLAUDE_CODE_EFFORT_LEVEL"),
        own=own_values(read),
        agent_teams=truthy(env("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS")),
        # Where a host manages the provider, Claude Code keeps a settings file's switches out of this environment.
        provider=_provider({p for p in PROVIDERS if truthy(env(f"CLAUDE_CODE_USE_{p.upper()}"))} or gateway(read)),
    )


class Snapshot:
    """What one hook call or command knows about this setup, built once at its entry; the registry and options are read
    at once, the rest on first use."""

    def __init__(self, hook_input: dict | None = None, sends_ids: bool = True) -> None:
        self.hook_input = hook_input
        self.session_id = (hook_input or {}).get("session_id")
        self.registry = cfg.load(hook_input)
        self.project: Path = cfg.project_dir(hook_input)
        self.read: dict = {}  # the settings files this run has read, by path
        self.options = resolve(self.registry, self.session_id if isinstance(self.session_id, str) else None, self.project,
                               self.read)
        self.sends_ids = sends_ids  # False on the Agent call fallback, whose `model` takes only an alias
        if hook_run:
            remember_limits(self.options)

    @cached_property
    def health(self) -> health.Health:
        return health.load(self.options.provider)

    @cached_property
    def allowed(self) -> allowlist.Allowlist:
        from . import allowlist
        return allowlist.read(self.session_id, (self.hook_input or {}).get("settings"), self.options.provider)

    @cached_property
    def _asks_later(self) -> dict[str, str]:
        """Each family whose alias can ask for a later model than its `newest` here, and that model's ID; none on a Claude Code
        known to be before them, or where the user pins the family."""
        reg = self.registry
        if self.options.provider in (UNKNOWN, *ALIAS_ONLY) or () < self.claude_code < reg.later_from:
            return {}
        return {n: i for n, i in reg.later_aliases.items() if not os.environ.get(f"ANTHROPIC_DEFAULT_{n.upper()}_MODEL")}

    @cached_property
    def maybe_later(self) -> dict[str, str]:
        """Those of `_asks_later` whose later model the lists let the alias run."""
        return {n: i for n, i in self._asks_later.items() if self.allowed.alias_permits(self.registry, n, i, self._near)}

    @cached_property
    def later(self) -> dict[str, str]:
        """Those of `maybe_later` whose alias runs that later model: as its last run here showed (`learn`), else on a
        Claude Code and in a region known to run it."""
        return {n: i for n, i in self.maybe_later.items() for older in [self._ran_older(n)]
                if older is False or older is None and (not self._in_doubt or self._listed_later(n, i))}

    def _listed_later(self, name: str, model_id: str) -> bool:
        """Whether a known Claude Code runs `model_id` for the alias of `name` because a list blocks the older model."""
        reg = self.registry
        runs = (reg.older_aliases.get(self.options.provider or "") or {}).get(name)
        return bool(self.claude_code and runs and self.allowed.alias_runs(reg, name, runs, True, self._near) == model_id)

    @cached_property
    def _in_doubt(self) -> bool:
        return not self.claude_code or self.options.provider == "bedrock" and self._regional()

    @cached_property
    def unsure(self) -> frozenset[str]:
        """Families whose alias may run an older model than `newest` here or a later one, with no run yet to tell."""
        return frozenset(n for n in self.older if n in self.maybe_later and self._ran_older(n) is None)

    def _ran_older(self, name: str) -> bool | None:
        return self.health.alias_older(name, self._where) if self.health.has_alias(name) else None

    @cached_property
    def _where(self) -> str:
        """A key for what decides the model an alias runs: the Claude Code version, and the AWS region and profile."""
        return store.sha256("\0".join([".".join(map(str, self.claude_code)), self._profile_region, *(os.environ.get(v, "") for v in (
            "ANTHROPIC_BEDROCK_REGION_PREFIX", "AWS_REGION", "AWS_DEFAULT_REGION", "AWS_PROFILE"))]).encode("utf-8", "replace"))[:16]

    @cached_property
    def _listed_at(self) -> str:
        """`_where` and the session's start folder, whose settings can hold a list."""
        folder = os.environ.get("CLAUDE_PROJECT_DIR") or str(self.project)
        return f"{self._where}-{store.sha256(folder.encode('utf-8', 'surrogatepass'))[:16]}"

    @cached_property
    def _profile_region(self) -> str:
        """The region the active AWS profile sets, where Bedrock takes it from there. The credentials file, which can set one
        too, holds keys and is never read."""
        if self.options.provider != "bedrock" or os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION"):
            return ""
        path = os.environ.get("AWS_CONFIG_FILE") or os.path.join(os.path.expanduser("~"), ".aws", "config")
        found, section = {}, ""
        for line in (store.read_head(path, 1 << 20) or b"").decode("utf-8", "replace").splitlines():
            line = re.split(r"(?:^|\s)[;#]", line)[0].rstrip()
            if line.startswith("["):
                section = re.sub(r"""^\[profile\s(["']?)([^\s"']+)\1\]$""", r"[profile \2]", line)
            elif value := re.fullmatch(r"region\s*=\s*(\S+)", line):
                found[section] = value[1]
        name = os.environ.get("AWS_PROFILE") or "default"
        return found.get(f"[profile {name}]") or name == "default" and found.get("[default]") or ""

    def learn(self, name: str, ran_as: str) -> None:
        """Keep what a run of `name`'s alias on `ran_as` shows. Where no table has the alias on an older model, that is whether
        it ran below `newest`, as under a list this path can't read. Else, or on an unknown version, it is whether it ran an
        older model than `maybe_later` names; an override, or a parent of that family, can have chosen the model in its place."""
        ran, tabled = cfg.version(ran_as, name), name in (self.registry.older_aliases.get(self.options.provider or "") or ())
        if not tabled:
            behind = () < ran < cfg.version(self.registry.newest.get(name, ""), name)
            if (ran and behind is not self.health.alias_behind(name, self._listed_at) and name not in self.parent_ids
                    and not os.environ.get(f"ANTHROPIC_DEFAULT_{name.upper()}_MODEL")):
                health.saw_behind(name, behind, self._listed_at, self.options.provider)
            if self.claude_code:
                return
        later = self.maybe_later.get(name)
        if ran and later and name not in self.parent_ids and not self.allowed.maps_other(self.registry, name, ""):
            older = ran < cfg.version(later, name)
            if self._ran_older(name) is not older:
                health.saw_alias(name, older, self._where, self.options.provider)

    @cached_property
    def claude_code(self) -> tuple[int, ...]:
        """The running Claude Code's version, or (). The slower read is only for where it changes the model that is sent: a
        list, or a provider whose alias ran an older one."""
        reg, older = self.registry, self.registry.older_aliases.get(self.options.provider or "", ())
        return launch.claude_code(path=self.allowed.allow is not None or not reg.later_aliases.keys().isdisjoint(older))

    def _regional(self) -> bool:
        """Whether Bedrock may run a prefix under which an alias can keep an older model (amazon-bedrock.md, When a default
        model would run outside your region)."""
        prefix = os.environ.get("ANTHROPIC_BEDROCK_REGION_PREFIX", "")
        if prefix in (*REGIONAL, "us", "global"):
            return prefix in REGIONAL
        model = self._near
        for region in (os.environ.get("AWS_REGION", ""), os.environ.get("AWS_DEFAULT_REGION", ""), *model.split(":")[3:4]):
            if re.fullmatch(AWS_REGION, region):
                return region.startswith(("eu-", "ap-"))
        if model.startswith(("us.", "us-gov.")):
            return False
        return not re.fullmatch(AWS_REGION, self._profile_region) or self._profile_region.startswith(("eu-", "ap-"))

    @property
    def _near(self) -> str:
        """The conversation's model as the mod or a tool hook names it, or ""."""
        model = (self.hook_input or {}).get("parent_model") or (self.hook_input or {}).get("model")
        return model if isinstance(model, str) else ""

    @property
    def near_family(self) -> str | None:
        """The family of the conversation's model, a model the user's or managed modelOverrides or the user's pin names too."""
        model, reg = self._near, self.registry
        found = next(iter(self.parent_ids), None) or reg.family(model) or self.placed(model)
        if found or not model:
            return found
        maps = self._override_maps(("project", "local"))
        return next((reg.family(i) for i, own in maps.items() if _plain_name(own) == _plain_name(model)), None)

    @cached_property
    def older(self) -> dict[str, str]:
        """Each family whose alias runs an older model than its `newest` here, or may (`unsure`), and that model's ID."""
        table = self.registry.older_aliases.get(self.options.provider or "") or {}
        return {n: i for n, i in table.items() if n not in self.later}

    def newest_id(self, name: str | None, own: bool = False) -> str | None:
        """The newest ID to send in place of `name`'s alias, or None to send the alias, as where the parent conversation
        already runs a later version of the family, which the alias keeps. A call that would run on the family anyway
        (`own`) keeps an alias that may run a later model, unless a parent on an older one holds it there or it would run past
        the cap."""
        parent = self.parent_ids.get(name or "")
        if name not in self.older or self._parent_later(name):
            return None
        if own and name in self.unsure and not parent and name not in self._past_cap:
            return None
        return self.registry.newest_id(name, self.options.provider, self.allowed, self.health, self._near)

    @cached_property
    def sendable(self) -> frozenset[str]:
        """Families whose alias runs an older model here and whose newest ID this path sends in its place."""
        reg, provider = self.registry, self.options.provider
        return frozenset(n for n in self.older
                         if self.sends_ids and reg.newest_id(n, provider, self.allowed, self.health, self._near))

    @cached_property
    def lagging(self) -> frozenset[str]:
        """Families whose alias runs an older model than `newest` here with no newest ID sent in its place, by the provider's
        table or as the user's pin, override or list leaves it; the router's own pick moves one family up from them."""
        return frozenset(n for n in self.registry.models
                         if n not in self.sendable and not self._parent_current(n) and self._behind(n))

    def _behind(self, name: str) -> bool:
        newest, pinned = self.registry.newest.get(name), os.environ.get(f"ANTHROPIC_DEFAULT_{name.upper()}_MODEL")
        if name in self.older and not pinned:
            return True
        if not newest or name in self.parent_ids:
            return False
        if (not pinned and (self.options.provider == "gateway" or not self.allowed.sent)
                and self.health.alias_behind(name, self._listed_at)):
            return True  # only a run shows what a gateway serves, or what a list that wasn't sent here leaves the alias on
        ran = self.alias_runs(name) or ""
        ran = self.overrides.get(ran.lower() if pinned else cfg.full_id(ran), ran)
        return () < cfg.version(ran, name) < cfg.version(newest, name)

    def alias_runs(self, name: str) -> str | None:
        """The model ID family `name`'s alias runs here once the user's pin and the lists count, "" where Claude Code runs the
        call on the conversation's model instead (`Allowlist.alias_runs`), or None where no table names one."""
        runs, later = self.runs_as(name, sent=False), () < self.registry.later_from <= self.claude_code
        if not self._in_doubt and self._ran_older(name) is not True:  # a list moves the alias on from the model it asks for
            runs = self._asks_later.get(name, runs)
        return runs and self.allowed.alias_runs(self.registry, name, runs, later, self._near)

    def step_name(self, name: str, cap: str | None, floor: str | None) -> str | None:
        """What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or None. Claude Code moves no blocked
        alias there and drops a name the lists block, so it is the alias only where they permit the model it asks for, else the
        newest ID they permit."""
        reg, lists, provider = self.registry, self.allowed, self.options.provider

        def inside(ran: str) -> bool:
            return not (cap and reg.stronger(ran, cap)) and (not reg.stronger(floor, ran) or reg.stronger(floor, name))
        pin = os.environ.get(f"ANTHROPIC_DEFAULT_{name.upper()}_MODEL", "").strip().lower()
        base = (reg.older_aliases.get(provider or "") or {}).get(name) or reg.newest.get(name)
        # On Mantle too the alias asks for the later one, though Mantle may not serve it.
        found = () if provider in (UNKNOWN, "gateway") else launch.claude_code(path=True)
        later = None if provider in (UNKNOWN, "gateway") or () < found < reg.later_from else reg.later_aliases.get(name)
        doubt = not found or provider == "bedrock" and self._regional()
        # In a region that may keep the older model, an override of the later one settles which the alias asks for.
        asks = {pin} if pin else {later, base} if doubt and not (found and later in self.overrides) else {later or base}
        maps = {} if pin else {i: self.overrides[cfg.full_id(i)] for i in asks if i and cfg.full_id(i) in self.overrides}
        given = [reg.family(to) or name for to in maps.values()]
        listed = [e for e in lists.allow or () if reg.family(e, twins=False) == name and cfg.version(e, name)]
        whole = not listed and not any(reg.family(e, twins=False) == name for e in lists.deny or ())
        if all(map(inside, (self.runs.get(name, name), *given))) and all(
                lists.step_permits(reg, name, i, self._near, pin or maps.get(i)) if i
                else whole and name in self.allowed.permitted(reg) for i in asks):
            return name
        # A version some provider or region may not serve is named only where a list or an override names it.
        known = [] if provider in (UNKNOWN, *ALIAS_ONLY) else [
            None if provider == "bedrock" and doubt else later, reg.newest.get(name), *reg.blocked_aliases.get(name, ())]
        known += maps
        ids = [e for e in listed if lists.lists_permit(reg, name, e.lower())]
        ids += [i for i in known if i and lists.permits_id(reg, name, i)]
        if provider in ("bedrock", "mantle", "vertex"):  # their own IDs come from the dated one
            ids = [cfg.full_id(i) for i in ids]
        ids = [i for i in ids if inside(self.runs.get(i.lower(), name))]
        # Named itself, a listed target goes out as it is, whichever version the alias asks for.
        targets = [] if ids or pin else [(cfg.version(i, name), to) for i, to in self.overrides.items() if reg.family(i, twins=False) == name
                                         and inside(reg.family(to) or name) and lists.target_permits(reg, name, i, to)]
        return max(targets)[1] if targets else max(ids, key=lambda i: cfg.version(i, name), default=None)

    def _parent_current(self, family: str) -> bool:
        """Whether a subagent naming `family`'s alias runs the parent's model, at or past the family's newest."""
        model, newest = self.parent_ids.get(family), self.registry.newest.get(family)
        return bool(model and newest and cfg.version(model, family) >= cfg.version(newest, family))

    def _parent_later(self, family: str) -> bool:
        """Whether a subagent naming `family`'s alias runs the parent's model, past the family's newest."""
        model, newest = self.parent_ids.get(family), self.registry.newest.get(family)
        return bool(model and newest and cfg.version(model, family) > cfg.version(newest, family))

    @cached_property
    def session_model(self) -> str | None:
        """The main session's model, see `session.model`."""
        from . import session
        return session.model(self.session_id, (self.hook_input or {}).get("transcript_path"), self)

    @cached_property
    def parent_ids(self) -> dict[str, str]:
        """The family of the parent conversation's model and that model, where it names a version: a subagent naming
        that family's alias runs on it (sub-agents.md, "Which version a model alias selects"). The parent is the mod's
        `parent_model`, else the `model` of a tool hook, which names the conversation the call comes from, a subagent's
        too (hooks.md, Common input fields), else on the main thread the session's model."""
        hook_input = self.hook_input or {}
        inside = hook_input.get("agent_id") or hook_input.get("parent_agent_id")
        # The mod's own payloads carry a `model` too, with no hook_event_name.
        tool_hook = str(hook_input.get("hook_event_name")).startswith(("PreToolUse", "PostToolUse"))
        return (self._versioned(hook_input.get("parent_model") or (hook_input.get("model") if tool_hook else None))
                or ({} if hook_input.get("parent_model") or inside else self._versioned(self.session_model)))

    def _versioned(self, model: object) -> dict[str, str]:
        """The family of a model ID that names a version, and the ID; empty for anything else."""
        model = model.strip().lower() if isinstance(model, str) else None
        family = self.registry.family(model, twins=False) if model else None
        return {family: model} if family and cfg.version(model, family) else {}

    @property
    def list_ids(self) -> dict[str, str]:
        """The version a family's alias runs where the tables for `newest` don't say, as availableModels and deniedModels
        see it, only where a list is set: `maybe_later` unless a run showed the older one, then `parent_ids`."""
        if self.allowed.allow is None and not self.allowed.deny:
            return {}
        return {**{n: i for n, i in self.maybe_later.items() if not self._ran_older(n)}, **self.parent_ids}

    def with_parent(self, model: object) -> Snapshot:
        """This snapshot for a subagent of a conversation on `model`, sharing every value the parent doesn't change."""
        twin = copy.copy(self)
        twin.hook_input = {**(self.hook_input or {}), "parent_model": model}
        for name in ("parent_ids", "_in_doubt", "maybe_later", "later", "unsure", "older", "sendable", "_past_cap", "permitted", "lagging",
                     "usable"):
            twin.__dict__.pop(name, None)
        return twin

    @cached_property
    def permitted(self) -> set[str]:
        """The registry models availableModels and deniedModels leave open to a subagent here, see `Allowlist.permitted`."""
        return self.allowed.permitted(self.registry, self.sendable, self.list_ids) - self.held_out

    @property
    def held_out(self) -> frozenset[str]:
        """The families whose alias would take the call past the cap (`_past_cap`) and that no newest ID stands in for."""
        return self._past_cap - self.sendable

    @cached_property
    def _past_cap(self) -> frozenset[str]:
        """The families the lists open and whose alias Claude Code would still run on the conversation's model (`alias_runs`),
        where that is past the user's cap or not known. On an unknown Claude Code, one the lists open to a later model isn't
        counted: only a run can settle it."""
        reg, cap = self.registry, self.options.cap
        if not cap or self.allowed.allow is None and not self.allowed.deny:
            return frozenset()
        inside = (self.hook_input or {}).get("agent_id") or (self.hook_input or {}).get("parent_agent_id")
        parent = (reg.family(self._near) or self.placed(self._near) or next(iter(self.parent_ids), None)
                  or (None if inside else self.options.session_family))
        if not any(reg.stronger(n, cap) for n in ([parent] if parent else reg.models)):
            return frozenset()
        return frozenset(n for n in self.allowed.permitted(reg, self.sendable, self.list_ids)
                         if self.alias_runs(n) == "" and (self.claude_code or n not in self.maybe_later))

    @cached_property
    def declared(self) -> dict[str, str]:
        """Each model name the user's own settings point a family at, and that family: an ANTHROPIC_DEFAULT_<FAMILY>_MODEL
        in the `env` of their settings.json, or what a modelOverrides entry maps a registry model's ID to. A project's and
        managed settings are left out: a project could name any model as a family below its own."""
        reg, found = self.registry, {}
        for env in _sections(store.claude_home() / "settings.json", "env", self.read) or ():
            for name in reg.models:
                for value in _values(env, f"ANTHROPIC_DEFAULT_{name.upper()}_MODEL"):
                    if isinstance(value, str) and value.strip():
                        found[_plain_name(value)] = name
        for key, value in self._override_maps(("policy", "project", "local")).items():
            family = reg.family(key)
            if family and isinstance(value, str) and value.strip():
                found.setdefault(_plain_name(value), family)
        return found

    def placed(self, model: object, session: bool = False) -> str | None:
        """The family of a model the registry can't place, as the user's own settings declare it, or as the mod, which reads
        the shell's variables too, sent it for the conversation's model; for the session's own model (`session`, a model
        nothing names included) the session_family option stands in."""
        name = _plain_name(model) if isinstance(model, str) else ""
        sent = (self.hook_input or {}).get("session_family") if name and name == _plain_name(self._near) else None
        return ((self.declared.get(name) if name else None) or (sent if isinstance(sent, str) and sent in self.registry.models else None)
                or (self.options.session_family if session else None))

    def runs_as(self, model: str | None, sent: bool = True, spawned: bool = False) -> str | None:
        """The model ID `model` runs as on this path: an ID with a version as named, else the one its family's alias
        runs here, or with `sent` the newest ID this path sends in its place; None where that isn't known. With
        `spawned`, for a subagent, an alias of the parent's family runs the parent's own model (`parent_ids`)."""
        reg, provider = self.registry, self.options.provider
        family = reg.family(model, twins=False)
        if not family or not isinstance(model, str) or provider == UNKNOWN:
            return None
        if cfg.version(model, family):
            return model
        if spawned and self._parent_later(family):
            return self.parent_ids[family]
        if sent and family in self.sendable:
            return reg.newest.get(family)
        if spawned and family in self.parent_ids:
            return self.parent_ids[family]
        return (os.environ.get(f"ANTHROPIC_DEFAULT_{family.upper()}_MODEL")
                or self.later.get(family) or self.older.get(family) or reg.newest.get(family))

    def pick(self, level: Level) -> ladder.Pick:
        """The ladder's pick for `level` among this setup's usable models."""
        return ladder.pick(self.registry, level, self.usable, self.lagging)

    def settle(self) -> None:
        """Write what reads only noticed: an outage the health table found too long. Dry runs skip it."""
        if "health" in vars(self):
            try:
                self.health.settle()
            except OSError:
                pass

    @cached_property
    def overrides(self) -> dict[str, str]:
        """modelOverrides, keyed by the lowercased model ID: each source as the mod read it, else as its settings file
        holds it, so a hook the mod sent no layer for still sees a map."""
        return self._override_maps()

    def _override_maps(self, skip: tuple[str, ...] = ()) -> dict[str, str]:
        from . import allowlist
        missing = [s for s in ("policy", "user", "project", "local") if s not in self.allowed.sent and s not in skip]
        if not missing and not skip:
            return dict(self.allowed.ids)
        layers = {s: layer for s, layer in self.allowed.efforts if s in self.allowed.sent and s not in skip}
        return dict(allowlist.from_layers({**layers, **override_layers(self.project, missing, self.read)}).ids)

    @cached_property
    def start(self) -> str | None:
        """The folder the session started in as plain text, None where its name has a character a refusal can't show."""
        folder = os.environ.get("CLAUDE_PROJECT_DIR")
        return cfg.plain_path(Path(folder)) if folder else None

    @cached_property
    def unread(self) -> tuple[str, ...]:
        """Each project or local settings file the mod sent no layer for that can't be read, as `<file> (<why>)`: it could
        hold a modelOverrides entry that moves a model outside a cap or a floor, or above the session's model. Only a file
        nested too deeply counts: Claude Code applies it, and can't apply a dangling link, a folder or an unreadable file. With a
        limit set, a file in a folder the hook moved into that sets a limit key counts too."""
        missing = [s for s in ("project", "local") if s not in self.allowed.sent]
        moved = foreign_keys(self.project, self.read, tuple(missing)) if missing and (self.options.cap or self.options.floor) else []
        return tuple(f"{shown(path, self.project)} ({why})" for path, why in unread_files(self.project, missing, self.read)
                     if why == DEEP) + tuple(f"{cfg.plain_path(path) or shown(path, self.project)}{SETS}{', '.join(keys)})"
                                             for path, keys in moved)

    @cached_property
    def fallback(self) -> tuple[str, tuple[str, ...]] | None:
        """The source that sets the `fallbackModel` chain Claude Code uses and its entries: the highest source that sets
        one, taken whole (settings.md, merge rules); a source the mod sent no layer for is read from its files."""
        from . import allowlist
        missing = [s for s in ("policy", "user", "project", "local") if s not in self.allowed.sent]
        layers = {s: layer for s, layer in self.allowed.efforts if s in self.allowed.sent}
        merged = allowlist.from_layers({**layers, **fallback_layers(self.project, missing, self.read)})
        return next(((s, tuple(layer["fallbackModel"])) for s, layer in merged.efforts if "fallbackModel" in layer), None)

    @cached_property
    def listed(self) -> allowlist.Allowlist:
        """The lists as Claude Code applies them: each source as the mod read it, else `availableModels` and the managed
        `deniedModels` as the settings files hold them, for a hook that runs before the mod sends its layers, such as SessionStart."""
        from . import allowlist
        missing = [s for s in ("policy", "user", "project", "local", "flag") if s not in self.allowed.sent]
        if not missing:
            return self.allowed
        layers = {s: layer for s, layer in self.allowed.efforts if s in self.allowed.sent}
        return allowlist.from_layers({**layers, **list_layers(self.project, missing, self.read)}, self.options.provider)

    @cached_property
    def effort_lock(self) -> str | None:
        """The level managed settings lock every request to (model-config.md), as the mod read the policy source, else as
        the managed settings files hold it."""
        from . import allowlist
        if "policy" in self.allowed.sent:
            return self.allowed.locked_effort()
        return allowlist.from_layers(locked_layer(self.read)).locked_effort()

    @cached_property
    def advisor(self) -> tuple[str, Path, str] | None:
        """The source, settings file and model of the `advisorModel` Claude Code uses: the highest of the managed, local,
        project and user settings that sets one."""
        paths = _paths(self.project)
        for source in ("policy", "local", "project", "user"):
            for path, data in _source(paths, source, self.read):
                if isinstance(data.get("advisorModel"), str):
                    return source, path, data["advisorModel"]
        return None

    @cached_property
    def web_search(self) -> tuple[str, Path, str] | None:
        """The source, settings file and value of the WEB_SEARCH_MODEL the session runs with: the highest of the managed,
        local, project and user settings whose `env` sets it, while this hook's environment holds that value. A `--settings`
        file or a launch environment that outranks the file leaves None."""
        paths, live = _paths(self.project), os.environ.get(WEB_SEARCH_MODEL)
        for source in ("policy", "local", "project", "user"):
            for path, data in _source(paths, source, self.read):
                env = data.get("env")
                value = next((v for v in reversed(_values(env, WEB_SEARCH_MODEL)) if isinstance(v, str)), None) \
                    if isinstance(env, dict) else None
                if value is not None:
                    return (source, path, value) if value == live else None
        return None

    @cached_property
    def runs(self) -> dict[str, str]:
        """Each name that runs on another family's model than the one the registry places it in, and that family: a
        family alias ANTHROPIC_DEFAULT_<FAMILY>_MODEL or modelOverrides points there, and a model ID modelOverrides maps
        there (model-config.md, Environment variables and Override model IDs per version). A target the registry can't
        place, such as a gateway's own name or an inference profile ARN, leaves the name its own family."""
        return {name: family for name, (family, _) in self._moves.items()}

    @cached_property
    def moved_by(self) -> dict[str, str]:
        """The setting that moves each name in `runs`."""
        return {name: setting for name, (_, setting) in self._moves.items()}

    @cached_property
    def _moves(self) -> dict[str, tuple[str, str]]:
        return self._found(self.overrides, frozenset())

    @cached_property
    def project_moves(self) -> frozenset[str]:
        """The names in `runs` that a project's settings move: they stop moving when the variables its `env` sets are
        unset and its modelOverrides are left out."""
        reg, session_id = self.registry, self.session_id
        if not self._moves:
            return frozenset()
        live = {v: os.environ[v] for n in reg.models for v in [f"ANTHROPIC_DEFAULT_{n.upper()}_MODEL"] if os.environ.get(v)}
        starts = [self.project, *(folders(session_id) if isinstance(session_id, str) else [])]
        replaced = frozenset(_set_by_project(starts, live, self.read))
        shell = launch.environ(os.environ.get("CLAUDE_PID"), replaced) if replaced else {}
        own = self._found(self._override_maps(("project", "local")), replaced, shell)
        return frozenset(name for name, (family, _) in self._moves.items() if own.get(name, (None, ""))[0] != family)

    def _found(self, maps: dict[str, str], unset: frozenset[str], shell: dict[str, str] | None = None) -> dict[str, tuple[str, str]]:
        """Each name that moves; the variables in `unset` hold what the shell set (`shell`), or nothing."""
        reg, found = self.registry, {}

        def moved(model_id: str) -> str | None:
            return reg.family(maps.get(model_id.strip().lower(), model_id)) or reg.family(model_id)
        for name in reg.models:
            variable = f"ANTHROPIC_DEFAULT_{name.upper()}_MODEL"
            pinned = (shell or {}).get(variable) if variable in unset else os.environ.get(variable)
            ids = [pinned] if pinned else [cfg.full_id(i) for i in (self.older.get(name), self.later.get(name), reg.newest.get(name)) if i]
            top = max((moved(i) or name for i in ids), key=reg.strength, default=name)
            if top != name:
                # The variable alone, or modelOverrides on the ID it or the alias resolves to.
                by = variable if pinned and reg.family(pinned) == top else "modelOverrides"
                found[name] = (top, by)
        for key, value in maps.items():
            if reg.family(key) and reg.family(value) and reg.family(value) != reg.family(key):
                found[key] = (reg.family(value), "modelOverrides")
        return found

    @cached_property
    def usable(self) -> list[str]:
        found = self.registry.available(self.options.cap, floor=self.options.floor, allowed=self.allowed, table=self.health,
                                        sendable=self.sendable, runs=self.runs, ids=self.list_ids)
        return [n for n in found if n not in self.held_out]
