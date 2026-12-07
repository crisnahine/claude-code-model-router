"""The model the conversation itself runs on, which subagents inherit by default, and whether it is one of the
setups the registry recommends for the session that plans and delegates."""
from __future__ import annotations

import datetime as _dt
import os
import sys

from . import router, settings, store, transcript
from .config import API_MEDIUM, DEFAULT_EFFORT, EFFORT_FROM, EFFORTS, XHIGH_DEFAULT, current, version
from .registry import ALIAS_ONLY, Registry

HEADER = "Model Router"  # $.ui.ask's chip takes 12 characters at most
AGAIN = "Ask again next session"
NEVER = "Don't ask again (/model-router check on brings this back)"
# --effort takes the five levels and ultracode, which starts the session at xhigh (model-config.md#adjust-effort-level).
LAUNCH_EFFORTS = {**{e: e for e in EFFORTS}, "ultracode": "xhigh"}


def _procargs(pid: int) -> list[str] | None:
    """macOS: the arguments of process `pid` from sysctl KERN_PROCARGS2, which holds a count, the executable path and
    its padding, the arguments, then the environment, which is never read."""
    import ctypes
    libc = ctypes.CDLL(None)
    libc.sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
                            ctypes.c_void_p, ctypes.c_size_t]
    mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
    size = ctypes.c_size_t(0)
    if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or size.value < 4:
        return None
    buf = ctypes.create_string_buffer(size.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
        return None
    raw = buf.raw[:size.value]
    count, rest = int.from_bytes(raw[:4], sys.byteorder), raw[4:].split(b"\0")[1:]
    while rest and rest[0] == b"":
        rest.pop(0)
    return [arg.decode("utf-8", "replace") for arg in rest[:count]]


def _argv(pid: object) -> list[str] | None:
    """The arguments of process `pid`, each one whole, or None where they can't be read, as on Windows."""
    if not isinstance(pid, str) or not pid.isdecimal() or not pid.isascii():
        return None
    try:
        if sys.platform.startswith("linux"):
            with open(f"/proc/{pid}/cmdline", "rb") as fh:
                return [arg.decode("utf-8", "replace") for arg in fh.read().split(b"\0")[:-1]]
        if sys.platform == "darwin":
            return _procargs(int(pid))
    except (OSError, ValueError, AttributeError, ImportError):
        pass
    return None


def _effort_flag(argv: list[str]) -> str | None:
    """The level of the first --effort flag before `--`, or None; a flag's text inside another argument isn't one."""
    for i, arg in enumerate(argv[1:], 1):
        if arg == "--":
            break
        value = argv[i + 1] if arg == "--effort" and i + 1 < len(argv) else arg[9:] if arg.startswith("--effort=") else None
        if value in LAUNCH_EFFORTS:
            return LAUNCH_EFFORTS[value]
    return None


def recommended(reg: Registry, family: str | None, effort: str | None) -> bool:
    floor = reg.session.get(family or "")
    return bool(floor) and effort in EFFORTS and EFFORTS.index(effort) >= EFFORTS.index(floor)


def older(reg: Registry, provider: str | None, model: object) -> bool:
    """Whether `model` runs an older version than its family's newest: the provider's alias where it lags (never on an
    alias-only provider, whose alias is the newest it serves), or an older full ID; an ID with no version to read counts
    as current."""
    family = reg.family(model, twins=False)
    if family not in reg.newest or not isinstance(model, str):
        return False
    name = model.lower().split("[")[0]
    if name == family:
        return provider not in ALIAS_ONLY and family in reg.older_aliases.get(provider or "", {})
    return () < version(name, family) < version(reg.newest[family], family)


def _pinned(snap: settings.Snapshot, family: str | None, model_id: str | None) -> str | None:
    """The effort CLAUDE_CODE_EFFORT_LEVEL fixes on `family` running as `model_id`, or None when it leaves the choice open."""
    env = str(snap.options.effort_level or "").lower()
    if env in EFFORTS:
        return env
    if env not in ("auto", "unset"):
        return None
    # auto or unset sends no level, so the session runs at the API's default for the model, or at Claude Code's default
    # held to maxEffortLevel when one is set.
    cap = snap.allowed.effort_cap(snap.registry, family, model_id)
    if cap:
        return router.capped(_default(family, model_id), cap)[0]
    return _default(family, model_id, api=True)


def _default(family: str | None, model_id: str | None, api: bool = False) -> str | None:
    """The effort a model runs at when nothing sets one, Claude Code's or with `api` the API's, or None on a model that
    takes none."""
    if current(model_id, family):
        return "medium" if not api or family in API_MEDIUM else "high"
    found = version(model_id or "", family or "")
    if found < EFFORT_FROM.get(family or "", ()):
        return None
    return "xhigh" if not api and found == XHIGH_DEFAULT.get(family or "") else "high"


def effort_on(snap: settings.Snapshot, model: str, launched: object = None, sent: bool = True) -> str | None:
    """The effort the main session runs at on `model` (an alias or ID) before its first request shows it: the pin, then
    `launched` (a --effort flag), then the settings files, then Claude Code's default, held to maxEffortLevel; None on a
    model that takes no effort; an organization's default isn't visible here. Without `sent`, a lagging alias runs the
    older model it names here, as the session's own model does, since the mod rewrites only Agent calls."""
    reg = snap.registry
    family, model_id = reg.family(model), snap.runs_as(model, sent)
    default = _default(family, model_id)
    if default is None:
        return None
    named = _pinned(snap, family, model_id) or (launched if launched in EFFORTS else None)
    effort = named or snap.allowed.saved_effort(reg, family, model_id) or default
    return router.capped(effort, snap.allowed.effort_cap(reg, family, model_id))[0]


def _named(family: str, effort: str | None) -> str:
    return f"{family.capitalize()}{f' at {effort}' if effort else ''}"


def _efforts(snap: settings.Snapshot, family: str) -> list[str]:
    """The efforts a session on `family` may pick: from its lowest recommended one up, held to maxEffortLevel, or only
    the pinned one since CLAUDE_CODE_EFFORT_LEVEL outranks /effort."""
    reg, model_id = snap.registry, snap.runs_as(family)
    floor, cap = reg.session[family], snap.allowed.effort_cap(reg, family, model_id) or "max"
    levels = [e for e in EFFORTS[EFFORTS.index(floor):] if EFFORTS.index(e) <= EFFORTS.index(cap)]
    pinned = _pinned(snap, family, model_id)
    if pinned:
        return [pinned] if pinned in levels else []
    return levels


def _remarks(*remarks: str | None) -> str:
    found = [r for r in remarks if r]
    return f" ({', '.join(found)})" if found else ""


def _model_choice(snap: settings.Snapshot, family: str | None, name: str, launched: object = None) -> dict | None:
    """Step one's choice of `name` without its label, with step two's efforts, or None when it can't run here at a
    recommended effort."""
    reg, options = snap.registry, snap.options
    efforts = _efforts(snap, name)
    if not efforts or name not in snap.allowed.permitted(reg, snap.sendable):
        return None
    # An alias that runs an older model here moves to the family's newest ID, or the family is left out.
    lagging = name in reg.older_aliases.get(options.provider or "", {})
    model = None if name == family else reg.newest_id(name, options.provider, snap.allowed, snap.health) if lagging else name
    if name != family and not model:
        return None
    runs = effort_on(snap, name, launched)
    # model-config.md: Claude Code's default effort on the current models, and max lasting one session unless the
    # environment sets it, which a pinned effort never reaches here.
    picks = [{"label": e + _remarks("Recommended" if not i else None, "Claude Code's default" if e == DEFAULT_EFFORT else None,
                                    "this session only" if e == "max" else None),
              "done": f"This session is now on {_named(name, e)}.", **({"effort": e} if e != runs else {})}
             for i, e in enumerate(efforts)]
    choice = {"family": name, **({"model": model} if model else {})}
    if len(picks) == 1:  # $.ui.ask pads one option with Yes and No, so a single effort goes with the model
        return {**choice, **{k: v for k, v in picks[0].items() if k != "label"}, "efforts": efforts}
    return {**choice, "efforts": efforts, "then": {
        "question": f"Which effort for {name.capitalize()}? Claude Code keeps this model and effort as your default for new sessions.",
        "header": HEADER, "options": picks}}


def check(snap: settings.Snapshot, model: object, locked: bool = False, launched: object = None) -> dict:
    """The session check for a session that starts below the recommended setups, or {} to ask nothing; `locked` means
    managed settings own session_check, and `launched` is a --effort level, used only where the arguments of the
    Claude Code process CLAUDE_PID names can't be read here."""
    reg, options, session_id = snap.registry, snap.options, snap.session_id
    if not isinstance(session_id, str) or not isinstance(model, str) or options.mode != "auto" or options.session_check == "off":
        return {}
    # Asked once per session; a plugin reload (as a don't-ask-again write causes) runs it again.
    if store.load_entry(settings.SWITCHES, session_id).get("checked"):
        return {}
    argv = _argv(os.environ.get("CLAUDE_PID"))
    if argv is not None:
        launched = _effort_flag(argv)
    family = reg.family(model)
    effort = effort_on(snap, model, launched, sent=False) if family else None
    stale = older(reg, options.provider, model)
    fine = recommended(reg, family, effort) and not stale

    def mark(entry: dict) -> None:
        entry["checked"] = True
        if family:
            entry["estimate"] = {"model": family, "effort": effort, "recommended": fine}
    store.mutate_entry(settings.SWITCHES, session_id, mark, max_age=settings.SWITCH_KEPT)
    # A session on an older model of its family is offered the newest one, as another family would be.
    # max_tier caps subagents, not the session, so it filters nothing here.
    current = None if stale else family
    choices = [c for c in (_model_choice(snap, current, n, launched) for n in reg.session) if c] if family and not fine else []
    if not choices:
        return {}
    strongest = max(choices, key=lambda c: reg.strength(c["family"]))
    for i, choice in enumerate(choices):
        floor, efforts = reg.session[choice["family"]], choice.pop("efforts")
        above = EFFORTS.index(floor) > EFFORTS.index(DEFAULT_EFFORT)
        choice["label"] = choice["family"].capitalize() + _remarks(
            "Recommended" if not i else "the strongest model" if choice is strongest else None,
            f"at {floor} effort{' or higher' if len(efforts) > 1 else ''}" if above else None)
    stay = {"label": f"Stay on {_named(family, effort)}", **({} if locked else {"then": {
        "question": "Ask about this again?", "header": HEADER, "options": [{"label": AGAIN}, {"label": NEVER, "check": "off"}]}})}
    question = (f"Model Router works best with a strong session to plan and delegate. This session is on "
                f"{_named(family, effort)}. Which model should it run on?")
    return {"question": question, "header": HEADER, "options": [*choices, stay]}


def observe(snap: settings.Snapshot, model: object, effort: object) -> None:
    """What the main loop's latest request carried, which the estimate at the session's start only guessed."""
    family = snap.registry.family(model)
    if not isinstance(snap.session_id, str) or not family:
        return
    level = effort if effort in EFFORTS else None
    setup = {"model": family, "effort": level, "recommended": recommended(snap.registry, family, level)
             and not older(snap.registry, snap.options.provider, model)}
    store.mutate_entry(settings.SWITCHES, snap.session_id, lambda entry: entry.update(setup=setup), max_age=settings.SWITCH_KEPT)


def record(session_id: str | None, model: object) -> None:
    if session_id and isinstance(model, str) and model:
        store.save_entry("sessions", session_id, {"model": model})


def transcript_tail(transcript_path: object, size: int) -> str | None:
    """The last `size` bytes of the transcript as text, or None when it can't be read."""
    if not isinstance(transcript_path, str) or not transcript_path:
        return None
    try:
        with open(os.path.expanduser(transcript_path), "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - size))
            return fh.read().decode("utf-8", "replace")
    except (OSError, ValueError):  # a NUL in the path is a ValueError
        return None


def handed_back(tail: str | None) -> bool:
    """Did the agent deliver a report through SubagentHandback? `tail` is the end of its transcript."""
    for _, block in transcript.rows(tail).tool_uses('"SubagentHandback"'):
        message = (block.get("input") or {}).get("message") if isinstance(block.get("input"), dict) else None
        if block.get("name") == "SubagentHandback" and isinstance(message, str) and message.strip():
            return True
    return False


def _row_model(row: object) -> str | None:
    """The model a main-thread row names: an assistant reply's, the `model` attachment's or the main thread's API request's."""
    if not isinstance(row, dict) or row.get("isSidechain"):
        return None  # a subagent's row, in versions that keep those in the same file
    kind, model = row.get("type"), None
    if kind == "attachment":
        found = row.get("attachment")
        found = found.get("identity") if isinstance(found, dict) and found.get("type") == "model" else None
        model = found.get("modelId") if isinstance(found, dict) else None
    elif kind == "api-request":
        # A subagent's request names its querySource "agent:...".
        source = row.get("querySource")
        main = isinstance(source, str) and (source == "sdk" or source.startswith("repl_main_thread"))
        params = row.get("params") if main else None
        model = params.get("model") if isinstance(params, dict) else None
    else:
        message = row.get("message")
        model = message.get("model") if isinstance(message, dict) else None
    return model if isinstance(model, str) and model and not model.startswith("<") else None


def from_transcript(transcript_path: object) -> tuple[str | None, float | None]:
    """The model the newest main-thread row names (a reply, the `model` attachment or an API request), read from the
    file's tail, and when it was written (None when its timestamp doesn't parse)."""
    tail = transcript_tail(transcript_path, 512 * 1024)
    if tail is None:
        return None, None
    for line in reversed(tail.split("\n")):
        if '"model' not in line or not any(kind in line for kind in ('"assistant"', '"attachment"', '"api-request"')):
            continue
        try:
            row = store.loads(line)
        except ValueError:
            continue
        model = _row_model(row)
        if model:
            try:
                at = _dt.datetime.fromisoformat(str(row.get("timestamp", "")).replace("Z", "+00:00")).timestamp()
            except ValueError:
                at = None
            return model, at
    return None, None


def model(session_id: str | None, transcript_path: object = None) -> str | None:
    """Best effort: the newer of the transcript's newest main-thread model row and what SessionStart or PostModelSwitch
    recorded, so a /model switch counts before the new model replies; a row with no readable time wins."""
    seen, at = from_transcript(transcript_path)
    entry = store.load_entry("sessions", session_id)
    recorded = entry.get("model")
    if recorded and (not seen or (at is not None and store.stamp(entry.get("_at")) > at)):
        return recorded
    return seen or recorded
