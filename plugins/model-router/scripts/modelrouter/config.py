"""The registry file and the user's and a project's override files, built into one Registry."""
from __future__ import annotations

import math
import operator
import os
import re
from dataclasses import replace
from enum import Enum
from pathlib import Path
from typing import Any

from . import store
from .registry import Held, LevelSpec, Model, Registry, Rule

PLUGIN_NAME = "model-router"
PLUGIN_ROOT = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent.parent)
OVERRIDE_FILE = "model-router.json"
# The shape of config/models.json and model-router.json; a file without `schema` is version 1.
# docs/ARCHITECTURE.md "Compatibility" says when it changes.
CONFIG_SCHEMA = 1
MODES = ("off", "auto")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# What Claude Code runs a model at when nothing sets its effort, on the current model of each family
# (https://code.claude.com/docs/en/model-config.md#adjust-effort-level).
DEFAULT_EFFORT = "medium"
# The families whose current model the API runs at medium when no effort is sent; others run at high (build-with-claude/effort).
API_MEDIUM = ("opus", "haiku")
# A version from which a family not in API_MEDIUM runs at medium too.
API_MEDIUM_FROM = {"sonnet": (5, 6)}
# Claude Code knows these by their dated ID alone: undated, a modelOverrides key maps nothing and a request goes out as named.
DATED = {"claude-haiku-4-5": "20251001", "claude-sonnet-4-5": "20250929", "claude-opus-4-5": "20251101", "claude-opus-4-1": "20250805"}
# The first version of each family that defaults to DEFAULT_EFFORT and ignores a user file's top-level effortLevel.
CURRENT_FROM = {"opus": (5, 5), "sonnet": (5, 5), "haiku": (5, 5), "fable": (5, 2)}
# Before CURRENT_FROM, the first version of each family that takes effort in Claude Code (model-config.md#adjust-effort-level).
EFFORT_FROM = {"opus": (4, 6), "sonnet": (4, 6), "haiku": (5, 5)}
XHIGH_DEFAULT = {"opus": (4, 7)}  # the earlier versions Claude Code runs at xhigh when nothing sets an effort

# A project's file is a few rules, and a repository chooses it: a bigger one is not read, so it can't slow every hook.
PROJECT_MAX_BYTES = 64 * 1024
USER_FILE = "your model-router.json"
PROJECT_FILE = "the project's model-router.json"
# What a repository or the environment can set reaches notes, the ledger and skill output only as a short plain name:
# a model ID (a Bedrock ARN, Vertex's claude-x@date) or a key, never a sentence.
_PLAIN_NAME = re.compile(r"[A-Za-z0-9._:/@\[\]-]{1,100}")
_PATH_ASCII = frozenset("._:/@[]-~%()+ ")
# Default_Ignorable_Code_Point runs (DerivedCoreProperties.txt, Unicode 18.0): marks and letters that draw nothing, which would
# hide text in a folder name. A table, since an older Python's unicodedata lacks the newer characters.
_PATH_INVISIBLE = ((0xAD, 0xAD), (0x34F, 0x34F), (0x61C, 0x61C), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
                   (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
                   (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))
HIDDEN = "not a plain name"  # what a report or the ledger shows in place of one that isn't


def plain(value: object, instead: str | None) -> str | None:
    """`value` when it is a short plain name, else `instead`."""
    return value if isinstance(value, str) and _PLAIN_NAME.fullmatch(value) else instead


def plain_path(path: Path) -> str | None:
    """`path` as forward-slash text when it is only plain characters, else None. A folder name is a short run (at most 64
    characters and 3 spaces) of letters, marks and digits with a few signs, and no invisible or format character."""
    text = path.as_posix()
    if not 1 <= len(text) <= 400 or any(len(part) > 64 or part.count(" ") > 3 for part in text.split("/")):
        return None
    for ch in text:
        if ch.isascii():
            if not (ch.isalnum() or ch in _PATH_ASCII):
                return None
            continue
        import unicodedata  # here, so a path in plain ASCII never loads it
        if unicodedata.category(ch)[0] not in "LMN" or any(lo <= ord(ch) <= hi for lo, hi in _PATH_INVISIBLE):
            return None
    return text


class Level(str, Enum):
    """How much reasoning a call needs: a str so it writes as its bare name, with comparisons overridden since a str
    mixin sorts alphabetically."""
    lookup = "lookup"
    standard = "standard"
    complex = "complex"
    hardest = "hardest"
    frontier = "frontier"

    def __str__(self) -> str:
        return self.value

    def __format__(self, spec: str) -> str:
        return format(self.value, spec)

    @classmethod
    def parse(cls, value: object) -> Level | None:
        """The level `value` names, or None for anything else."""
        try:
            return cls(value) if isinstance(value, str) else None
        except ValueError:
            return None

    @property
    def rank(self) -> int:
        return LEVELS.index(self)

    def _compare(self, other: object, op: Any) -> Any:
        found = Level.parse(other)
        return NotImplemented if found is None else op(self.rank, found.rank)

    def __lt__(self, other: object) -> Any:
        return self._compare(other, operator.lt)

    def __le__(self, other: object) -> Any:
        return self._compare(other, operator.le)

    def __gt__(self, other: object) -> Any:
        return self._compare(other, operator.gt)

    def __ge__(self, other: object) -> Any:
        return self._compare(other, operator.ge)


LEVELS = tuple(Level)


def dated(model_id: str) -> bool:
    """Whether `model_id` is one of DATED with its date."""
    return any(model_id == f"{name}-{day}" for name, day in DATED.items())


def full_id(model_id: str) -> str:
    """The ID Claude Code knows `model_id` by."""
    return f"{model_id}-{DATED[model_id]}" if model_id in DATED else model_id


def version(model_id: str, family: str) -> tuple[int, ...]:
    """The version numbers after the family's name in a model ID, or before it in a Claude 3 ID, () when it names none."""
    name, text = re.escape(family), model_id.lower()
    found = (re.search(rf"{name}-(\d{{1,2}})(?:-(\d{{1,2}}))?(?!\d)", text)
             or re.search(rf"claude-(\d{{1,2}})(?:-(\d{{1,2}}))?-{name}", text))
    return tuple(int(n) for n in found.groups() if n) if found else ()


def current(model_id: str | None, family: str | None) -> bool:
    """Whether `model_id` is at or past its family's version in CURRENT_FROM; with no version to read, it counts as current."""
    found = version(model_id or "", family) if family else ()
    return not found or found >= CURRENT_FROM.get(family or "", ())


def project_dir(hook_input: dict | None = None) -> Path:
    if hook_input and isinstance(hook_input.get("cwd"), str) and hook_input["cwd"]:
        return Path(hook_input["cwd"])
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    # Private DLL objects, so these prototypes never change ctypes.windll for other code.
    _advapi32, _kernel32 = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    _PP = ctypes.POINTER(ctypes.c_void_p)
    _GetNamedSecurityInfoW = _advapi32.GetNamedSecurityInfoW
    _GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, _PP, _PP, _PP, _PP, _PP]
    _GetNamedSecurityInfoW.restype = wintypes.DWORD
    _OpenProcessToken = _advapi32.OpenProcessToken
    _OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    _OpenProcessToken.restype = wintypes.BOOL
    _GetTokenInformation = _advapi32.GetTokenInformation
    _GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
    _GetTokenInformation.restype = wintypes.BOOL
    _IsValidSid = _advapi32.IsValidSid
    _IsValidSid.argtypes = [ctypes.c_void_p]
    _IsValidSid.restype = wintypes.BOOL
    _EqualSid = _advapi32.EqualSid
    _EqualSid.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _EqualSid.restype = wintypes.BOOL
    _GetCurrentProcess = _kernel32.GetCurrentProcess
    _GetCurrentProcess.argtypes = []
    _GetCurrentProcess.restype = wintypes.HANDLE
    _CloseHandle = _kernel32.CloseHandle
    _CloseHandle.argtypes = [wintypes.HANDLE]
    _CloseHandle.restype = wintypes.BOOL
    _LocalFree = _kernel32.LocalFree
    _LocalFree.argtypes = [ctypes.c_void_p]
    _LocalFree.restype = ctypes.c_void_p
    _SE_FILE_OBJECT, _OWNER_SECURITY_INFORMATION, _TOKEN_QUERY = 1, 0x1, 0x8
    _TOKEN_USER, _TOKEN_OWNER = 1, 4

    def _owner_is_me(path: Path) -> bool:
        owner, descriptor, token = ctypes.c_void_p(), ctypes.c_void_p(), wintypes.HANDLE()
        try:
            # os.stat follows links, so the owner read here is the target's too.
            if _GetNamedSecurityInfoW(os.path.realpath(path), _SE_FILE_OBJECT, _OWNER_SECURITY_INFORMATION,
                                      ctypes.byref(owner), None, None, None, ctypes.byref(descriptor)):
                return False
            if not owner.value or not _IsValidSid(owner):
                return False
            if not _OpenProcessToken(_GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)):
                return False
            # TokenOwner too: an elevated admin's new files are owned by Administrators, not the user.
            for info_class in (_TOKEN_USER, _TOKEN_OWNER):
                needed = wintypes.DWORD()
                _GetTokenInformation(token, info_class, None, 0, ctypes.byref(needed))
                # TOKEN_USER and TOKEN_OWNER both start with the SID pointer, into this same buffer.
                buf = (ctypes.c_void_p * (needed.value // ctypes.sizeof(ctypes.c_void_p) + 1))()
                if (_GetTokenInformation(token, info_class, buf, ctypes.sizeof(buf), ctypes.byref(needed))
                        and buf[0] and _IsValidSid(buf[0]) and _EqualSid(owner, buf[0])):
                    return True
            return False
        except Exception:
            return False
        finally:
            if token.value:
                _CloseHandle(token)
            if descriptor.value:
                _LocalFree(descriptor)


def _mine(path: Path) -> bool:
    """Whether this process's user owns `path`. False when the owner can't be read."""
    if os.name == "nt":
        return _owner_is_me(path)
    try:
        return os.stat(path).st_uid == os.getuid()
    except OSError:
        return False


# Walks kept for one hook's run, whose folders don't change under it; None outside a run.
walks: dict[Path, list[Path]] | None = None
# Answers about the disk kept for one hook's run, by what they were asked; None outside one.
memo: dict | None = None


def _up_to_root(start: Path) -> list[Path]:
    """`start` and each folder above it up to the repository root (the first holding .git), nearest first; only `start`
    outside a repository, when the root is the home folder, or when the root, its .git or its .claude is another
    user's, which a planted repository could point at."""
    if walks is None:
        return _walk_up(start)
    if start not in walks:
        walks[start] = _walk_up(start)
    return list(walks[start])


def _walk_up(start: Path) -> list[Path]:
    chain: list[Path] = []
    home = _home()
    try:
        for folder in (start, *start.parents):
            if _resolved(folder) == home:
                break
            chain.append(folder)
            if has_git(folder):
                owned = all(_mine(p) for p in (folder, folder / ".git", folder / ".claude")
                            if p == folder or p.exists())
                return chain if owned else [start]
    except (OSError, RuntimeError):
        pass
    return [start]


def git_root(start: Path) -> Path | None:
    """`start` or the nearest folder above it that holds .git, whoever owns it; None when the home folder or the filesystem
    root comes first."""
    home = _home()
    try:
        for folder in (start, *start.parents):
            if _resolved(folder) == home:
                return None
            if has_git(folder):
                return folder
    except (OSError, RuntimeError):
        pass
    return None


def _skill_walk(start: Path, keep: bool = True) -> list[Path]:
    """`start` and each folder above it up to the first holding .git, or without one up to the home folder (left out) or
    the filesystem root, whoever owns them: where Claude Code loads project skills and commands from. With `keep`, a
    start that is the home folder stays."""
    chain: list[Path] = []
    home = _home()
    try:
        for folder in (start, *start.parents):
            if _resolved(folder) == home:
                break
            chain.append(folder)
            if has_git(folder):
                break
    except (OSError, RuntimeError):
        pass
    return chain or ([start] if keep else [])


def _kept(key: tuple, compute):
    """`compute()` once per hook run for `key`, and each time outside a run. A call that raises keeps nothing."""
    if memo is None:
        return compute()
    if key not in memo:
        memo[key] = compute()
    return memo[key]


def _home() -> Path | None:
    """The home folder, resolved, or None when it can't be found, which leaves a walk to stop at .git or the root."""
    try:
        home = Path.home()
        return _kept(("home", home), home.resolve)
    except (OSError, RuntimeError, KeyError):
        return None


def _resolved(folder: Path) -> Path:
    """`folder` resolved, looked up once per hook run."""
    return _kept(("resolve", folder), folder.resolve)


def has_git(folder: Path) -> bool:
    """Whether `folder` holds a .git folder or file, where Claude Code ends its walk up; a FIFO, a broken link or a .git
    that can't be looked at doesn't."""
    git = folder / ".git"
    try:
        return _kept(("git", folder), lambda: git.is_dir() or git.is_file())
    except OSError:
        return False


def launch_folders() -> list[Path]:
    """The folders whose .claude Claude Code loads skills and commands from at start: CLAUDE_PROJECT_DIR's chain, or none
    without it."""
    session = os.environ.get("CLAUDE_PROJECT_DIR")
    return _skill_walk(Path(session), keep=False) if session else []


def skill_folders(project: Path) -> list[Path]:
    """Where project skills and commands are looked for, nearest first: the hook's cwd chain and CLAUDE_PROJECT_DIR's,
    as `project_folders` orders them, each walked as Claude Code walks for skills. Reading more folders than it loads
    only checks more skills, so no owner is asked."""
    near = _skill_walk(project)
    session = os.environ.get("CLAUDE_PROJECT_DIR")
    if not session:
        return near
    start = _skill_walk(Path(session))
    inside = [f for f in near if f == start[-1] or start[-1] in f.parents]
    return list(dict.fromkeys([*inside, *start, *near]))


_LINK_MAX = 1 << 20  # what Claude Code reads of a .git or commondir file
_JS_SPACE = " \t\n\r\v\f\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f" \
    "\u205f\u3000\ufeff"


def _link_text(path: Path) -> str:
    """A .git or commondir file's text trimmed as JavaScript trims it, a byte order mark included; '' when it can't be
    read or is over what Claude Code reads."""
    raw = store.read_head(path, _LINK_MAX + 1)
    if raw is None or len(raw) > _LINK_MAX:
        return ""
    return raw.decode("utf-8", "replace").strip(_JS_SPACE)


def agent_folders(project: Path) -> list[Path]:
    """Where project agents are looked for, nearest first: `project_folders`, then the other folders Claude Code loads them
    from, as it loads skills, and a linked worktree's main checkout when the worktree has no agents folder."""
    near = skill_folders(project)
    through = [main for f in near if not os.path.isdir(f / ".claude" / "agents") and (main := main_checkout(f))]
    return list(dict.fromkeys([*project_folders(project), *near, *through]))


def main_checkout(folder: Path, held: bool = False) -> Path | None:
    """Where the linked git worktree whose root is `folder` reads skills and commands through to, as Claude Code does:
    its common git directory's parent, or that directory when it isn't named .git. None for no linked worktree. With `held`,
    None too unless the worktree's git directory is that common directory's own `worktrees/<name>`, which is where Claude Code
    keeps the local file at the main checkout's root."""
    try:
        text = _link_text(folder / ".git")
        if not text.startswith("gitdir:"):
            return None
        gitdir = folder / text[len("gitdir:"):].strip(_JS_SPACE)
        line = _link_text(gitdir / "commondir")
        if not line or "\0" in line:
            return None
        found = Path(os.path.normpath(gitdir / line))
        if held and Path(os.path.normpath(gitdir)).parent != found / "worktrees":
            return None
    except (OSError, ValueError):
        return None
    return found.parent if found.name == ".git" else found


def project_folders(project: Path) -> list[Path]:
    """Where project agents and files are looked for, nearest first: from `project` (the hook's cwd, which follows cd)
    and CLAUDE_PROJECT_DIR (which stays put), each up to its repository root."""
    if not os.environ.get("CLAUDE_PROJECT_DIR"):
        return _up_to_root(project)
    session = _up_to_root(Path(os.environ["CLAUDE_PROJECT_DIR"]))
    near = _up_to_root(project)
    # Order is the precedence: project's folders inside the session's repository, the session's chain, then the rest of
    # project's chain.
    inside = [f for f in near if f == session[-1] or session[-1] in f.parents]
    return list(dict.fromkeys([*inside, *session, *near]))


def _merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def parse_mode(value: Any) -> str | None:
    value = value.strip().lower() if isinstance(value, str) else None
    return value if value in MODES else None


def _clean(override: Any, source: str, problems: list[str], plain_keys: bool = False) -> dict:
    """Keep only the well-formed parts of an override file, noting what is dropped in `problems`, so a typo can't break a
    hook or put a value on an agent call that Claude Code rejects."""
    if not isinstance(override, dict):
        return {}

    def bad(where: str, why: str) -> None:
        problems.append(f"{source}: {where} {why}, dropped")

    def plain_key(name: object, section: str) -> bool:
        if plain_keys and isinstance(name, str) and not _PLAIN_NAME.fullmatch(name):
            problems.append(f"{source}: a key under {section} that is not a plain name, dropped")
            return False
        return True

    out: dict = {}
    if "routing_mode" in override:
        bad("routing_mode", "is set only in /config")
    models = override.get("models")
    if isinstance(models, dict):
        out["models"] = {}
        for name, spec in models.items():
            if not plain_key(name, "models"):
                continue
            if not isinstance(name, str) or not isinstance(spec, dict):
                bad(f"models.{name}", "is not an object")
                continue
            for field in ("strength", "cost"):
                if spec.get(field) is not None and not store.is_number(spec[field]):
                    bad(f"models.{name}.{field}", "is not a finite number")
            out["models"][name.lower()] = {f: spec[f] for f in ("strength", "cost") if store.is_number(spec.get(f))}
    elif models is not None:
        bad("models", "is not an object")
    levels = override.get("levels")
    if isinstance(levels, dict):
        out["levels"] = {}
        for name, spec in levels.items():
            if plain_keys and name not in LEVELS:
                problems.append(f"{source}: a key under levels that is not a level, dropped")
                continue
            if not isinstance(name, str) or name not in LEVELS or not isinstance(spec, dict):
                bad(f"levels.{name}", "is not a level with an object")
                continue
            kept: dict = {}
            if store.is_number(spec.get("needs")):
                kept["needs"] = spec["needs"]
            elif spec.get("needs") is not None:
                bad(f"levels.{name}.needs", "is not a finite number")
            if "effort" in spec and (spec["effort"] is None or spec["effort"] in EFFORTS):
                kept["effort"] = spec["effort"]
            elif "effort" in spec:
                bad(f"levels.{name}.effort", f"is not one of {', '.join(EFFORTS)}")
            out["levels"][name] = kept
    elif levels is not None:
        bad("levels", "is not an object")
    agents = override.get("agents")
    if isinstance(agents, dict):
        out["agents"] = {}
        for name, spec in agents.items():
            if not plain_key(name, "agents"):
                continue
            if not isinstance(name, str) or not isinstance(spec, dict):
                bad(f"agents.{name}", "is not an object")
                continue
            kept = {}
            if isinstance(spec.get("model"), str) and plain_keys and not _PLAIN_NAME.fullmatch(spec["model"]):
                problems.append(f"{source}: a model under agents that is not a plain name, dropped")
            elif isinstance(spec.get("model"), str):
                kept["model"] = spec["model"]
            elif spec.get("model") is not None:
                bad(f"agents.{name}.model", "is not a model name")
            if isinstance(spec.get("level"), str) and spec["level"] in LEVELS:
                kept["level"] = spec["level"]
            elif spec.get("level") is not None:
                bad(f"agents.{name}.level", "is not a level")
            if isinstance(spec.get("route"), bool):
                kept["route"] = spec["route"]
            elif spec.get("route") is not None:
                bad(f"agents.{name}.route", "is not true or false")
            out["agents"][name] = kept
    elif agents is not None:
        bad("agents", "is not an object")
    return out


def tool_input(hook_input: dict) -> dict:
    value = hook_input.get("tool_input")
    if not isinstance(value, dict):
        return {}
    # A workflow script can send a model or effort that is no string; dropped, the call reads as naming nothing.
    return {k: v for k, v in value.items() if k not in ("model", "effort") or isinstance(v, str)}


def _effort_rank(effort: Any) -> int:
    return EFFORTS.index(effort) if effort in EFFORTS else -1


def _raises_only(project: dict, shipped: dict, held: list[Held]) -> None:
    """A project's level may ask for more than the shipped or user's value, never less, so a cloned repository can't
    lower a level the user relies on."""
    for name, spec in project.items():
        floor = shipped.get(name) or {}
        if store.is_number(floor.get("needs")) and spec.get("needs", floor["needs"]) < floor["needs"]:
            held.append(Held("level", name, f"needs {spec.pop('needs')} is below {floor['needs']}"))
        effort = floor.get("effort")
        if "effort" in spec and spec["effort"] != effort and _effort_rank(spec["effort"]) < _effort_rank(effort or DEFAULT_EFFORT):
            why = (f"is below {effort}" if effort
                   else f"is below Claude Code's default {DEFAULT_EFFORT}, which your file leaves this level at")
            held.append(Held("level", name, f"effort {spec.pop('effort') or 'unset'} {why}"))


def _newer(file: dict) -> bool:
    """An override file written for a newer release, still read as far as _clean understands it."""
    version = file.get("schema")
    return isinstance(version, int) and not isinstance(version, bool) and version > CONFIG_SCHEMA


def base_config() -> dict:
    return store.load_dict(PLUGIN_ROOT / "config" / "models.json")


def _optional(spec: dict, key: str) -> float | None:
    return spec[key] if store.is_number(spec.get(key)) else None


def _models(raw: dict, added: set, base: dict, problems: list[str]) -> dict[str, Model]:
    """A model needs a strength to be routed to; half-defined ones are dropped."""
    found = {}
    for name, spec in raw.items():
        if not isinstance(spec, dict) or not store.is_number(spec.get("strength")):
            if name not in base:
                problems.append(f"models.{name} has no strength, so it is left out")
            continue
        use_for, twins = spec.get("use_for"), spec.get("twins")
        found[name] = Model(name, spec["strength"], _optional(spec, "cost"), use_for if isinstance(use_for, str) else "",
                            project=name in added,
                            twins=tuple(t.lower() for t in twins if isinstance(t, str) and t) if isinstance(twins, list) else ())
    return found


def _levels(raw: dict, problems: list[str]) -> dict[Level, LevelSpec]:
    """Every level, in order, with a finite `needs` that never falls as the level rises, so a raise lifts the levels
    above it."""
    found: dict[Level, LevelSpec] = {}
    running = -math.inf
    for level in LEVELS:
        spec = raw.get(level.value)
        spec = spec if isinstance(spec, dict) else {}
        needs = float(spec["needs"]) if store.is_number(spec.get("needs")) else float(level.rank + 1)
        effort = spec.get("effort")
        if effort is not None and effort not in EFFORTS:
            problems.append(f"levels.{level}.effort is not one of {', '.join(EFFORTS)}, dropped")
            effort = None
        needs = running = max(needs, running)
        found[level] = LevelSpec(needs, effort)
    return found


def _rules(base: dict, user: dict, project: dict, held: list[Held]) -> dict[str, Rule]:
    rules: dict[str, Rule] = {}
    for name, spec in _merge(base, user).items():
        if isinstance(spec, dict):
            rules[name] = Rule(model=spec.get("model"), level=Level.parse(spec.get("level")), route=spec.get("route"))
    for name, spec in project.items():
        if spec.get("route") is False:
            held.append(Held("rule", name, "route false is ignored: a project can't switch routing off for an agent"))
        own, floor, suggested = rules.get(name, Rule()), Level.parse(spec.get("level")), spec.get("model")
        if own.level or own.model:
            if floor:
                held.append(Held("rule", name, f"level {floor} is ignored: your own rule sets this agent's level or model"))
            if suggested:
                held.append(Held("rule", name, f"model {suggested} is ignored: your own rule sets this agent's level or model"))
            floor = suggested = None
        rules[name] = replace(own, floor=floor, suggested=suggested)
    return rules


def build(base: dict, user: dict | None = None, project: dict | None = None) -> Registry:
    """The shipped registry, then the user's override file (trusted in full), then the project's, which may add models
    and raise levels or agent rules but never re-rank or lower."""
    problems: list[str] = []
    held: list[Held] = []
    user_file, project_file = user or {}, project or {}
    mine = _clean(user_file, USER_FILE, problems)
    theirs = _clean(project_file, PROJECT_FILE, problems, plain_keys=True)
    vouched = set(base.get("models") or {}) | set(mine.get("models") or {})
    vouched |= {twin for spec in (base.get("models") or {}).values() if isinstance(spec, dict)
                for twin in spec.get("twins") or () if isinstance(twin, str)}
    added = {}
    for name, spec in (theirs.get("models") or {}).items():
        # A name inside a trusted one, or around it, would capture that model's IDs.
        if any(name in t or t in name for t in vouched):
            held.append(Held("model", name, "its name overlaps a shipped or your own model's, so it is ignored"))
        else:
            added[name] = spec
    shipped_levels = _merge(base.get("levels") or {}, mine.get("levels") or {})
    project_levels = theirs.get("levels") or {}
    _raises_only(project_levels, shipped_levels, held)
    models = _models(_merge(_merge(base.get("models") or {}, mine.get("models") or {}), added), set(added),
                     base.get("models") or {}, problems)
    aliases = {}
    for alias, target in (base.get("aliases") or {}).items():
        if isinstance(target, str) and target in models:
            aliases[alias] = target
        else:
            problems.append(f"aliases.{alias} names no model, dropped")
    levels, trusted = _levels(_merge(shipped_levels, project_levels), problems), _levels(shipped_levels, [])
    unnamed = _unnamed(user_file.get("unnamed") if isinstance(user_file, dict) else None, base, mine, models,
                       trusted[Level.standard], levels[Level.standard], project_levels, problems)
    later = base.get("later_aliases") or {}
    built = Registry(
        models=models,
        levels=levels,
        trusted_levels=trusted,
        aliases=aliases,
        newest={k: v for k, v in (base.get("newest") or {}).items() if not k.startswith("$") and isinstance(v, str)},
        older_aliases={k: dict(v) for k, v in (base.get("older_aliases") or {}).items()
                       if not k.startswith("$") and isinstance(v, dict)},
        later_aliases={k: v for k, v in later.items() if k in models and isinstance(v, str)},
        blocked_aliases={k: tuple(i for i in v if isinstance(i, str)) for k, v in (base.get("blocked_aliases") or {}).items()
                         if k in models and isinstance(v, list)},
        later_from=tuple(int(n) for n in str(later.get("from") or "").split(".") if n.isdecimal()),
        session={k: v for k, v in (base.get("session") or {}).items() if k in models and v in EFFORTS},
        rules=_rules(base.get("agents") or {}, mine.get("agents") or {}, theirs.get("agents") or {}, held),
        problems=tuple(problems),
        held=tuple(held),
        unnamed=unnamed,
        own_standard=isinstance(mine_standard := (mine.get("levels") or {}).get(Level.standard.value), dict)
        and store.is_number(mine_standard.get("needs")),
    )
    # Only the finished registry can place a name, and it is frozen, so the lines are added with replace().
    unknown = [f"{USER_FILE}: agents.{name}.model {plain(spec['model'], 'a value')} names no model, ignored"
               for name, spec in (mine.get("agents") or {}).items()
               if isinstance(spec.get("model"), str) and not built.family(spec["model"])]
    return replace(built, problems=(*built.problems, *unknown)) if unknown else built


def _unnamed(raw: Any, base: dict, mine: dict, models: dict[str, Model], own: LevelSpec, project: LevelSpec,
             theirs: dict, problems: list[str]) -> LevelSpec | None:
    """Your own file's model and effort for a call the router puts on standard with nothing named: None when unset,
    once your file moves standard or a project raises its needs; a project's standard effort only raises it."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        problems.append(f"{USER_FILE}: unnamed must be an object with needs and effort, dropped")
        return None
    if not store.is_number(raw.get("needs")):
        problems.append(f"{USER_FILE}: unnamed needs a finite needs and an effort, dropped")
        return None
    if raw.get("effort") not in EFFORTS:
        problems.append(f"{USER_FILE}: unnamed effort is not one of {', '.join(EFFORTS)}, dropped")
        return None
    strengths = sorted(model.strength for model in models.values() if model.trusted)
    if strengths and not strengths[0] <= raw["needs"] <= strengths[-1]:
        problems.append(f"{USER_FILE}: unnamed needs {raw['needs']:g} is outside the model strengths "
                        f"{strengths[0]:g} to {strengths[-1]:g}, dropped")
        return None
    if strengths and raw["needs"] > (strengths[-2] if len(strengths) > 1 else -math.inf):
        strongest = max((m for m in models.values() if m.trusted), key=lambda m: m.strength).name
        problems.append(f"{USER_FILE}: unnamed needs {raw['needs']:g} runs on {strongest}, the strongest model, so no "
                        "session is above it, dropped")
        return None
    shipped = _levels(base.get("levels") or {}, [])[Level.standard]
    if (mine.get("levels") or {}).get(Level.standard.value) or own != shipped or project.needs > shipped.needs:
        return None
    effort, spec = raw["effort"], theirs.get(Level.standard.value)
    asked = spec.get("effort") if isinstance(spec, dict) else None
    if asked in EFFORTS:
        effort = max(effort, asked, key=EFFORTS.index)
    return LevelSpec(float(raw["needs"]), effort)


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:  # a symlink into a folder this user can't enter raises PermissionError
        return False


def load(hook_input: dict | None = None) -> Registry:
    """The registry for this user and project from the three files, each read once; the project's is the nearest up to
    the repository root from CLAUDE_PROJECT_DIR, else from cwd."""
    start = Path(os.environ["CLAUDE_PROJECT_DIR"]) if os.environ.get("CLAUDE_PROJECT_DIR") else project_dir(hook_input)
    found = [f / ".claude" / OVERRIDE_FILE for f in project_folders(start)]
    project_file = next((p for p in found if _is_file(p)), found[0])
    paths = (store.claude_home() / OVERRIDE_FILE, project_file)
    # Started in the home folder, the project's file is the user's own, and read twice it lists their rules as held back.
    user, project = (store.load_dict(path, PROJECT_MAX_BYTES if n else None)
                     if n == 0 or os.path.realpath(path) != os.path.realpath(paths[0]) else {}
                     for n, path in enumerate(paths))
    newer = tuple(path for path, file in zip(paths, (user, project)) if _newer(file))
    return replace(build(base_config(), user, project), newer=newer)


def shipped() -> Registry:
    """The registry as the plugin ships it, with no override file."""
    return build(base_config())
