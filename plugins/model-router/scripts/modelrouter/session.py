"""The model the conversation itself runs on, which subagents inherit by default, and whether it is one of the
setups the registry recommends for the session that plans and delegates."""
from __future__ import annotations

import os
from pathlib import Path

from . import launch, settings, store
from .config import API_MEDIUM, API_MEDIUM_FROM, DEFAULT_EFFORT, EFFORT_FROM, EFFORTS, XHIGH_DEFAULT, base_config, current, load, project_dir, version
from .registry import ALIAS_ONLY, Registry

HEADER = "Model Router"  # $.ui.ask's chip takes 12 characters at most
AGAIN = "Ask again next session"
NEVER = "Don't ask again (/model-router check on brings this back)"
# --effort takes the five levels and ultracode, which starts the session at xhigh (model-config.md#adjust-effort-level).
LAUNCH_EFFORTS = {**{e: e for e in EFFORTS}, "ultracode": "xhigh"}


_argv = launch.argv


def _flag(argv: list[str], name: str) -> str | None:
    """The value Claude Code takes for option `name`: the last one given. Where the arguments can't be read for sure, the
    last that may be one."""
    found, sure = launch.options(argv)
    values = [value for option, value in found if option == name] if sure else launch.mentions(argv, name)
    return values[-1] if values else None


def _effort_flag(argv: list[str]) -> str | None:
    """The level the --effort flag sets, or None."""
    return LAUNCH_EFFORTS.get(_flag(argv, "--effort") or "")


def _model_flag(argv: list[str], registry: Registry | None = None) -> str | None:
    """The model the --model flag names, or None. Where the arguments can't be read for sure, any mention may be another
    option's value, so of two or more, the weakest model the registry places."""
    mentions = launch.mentions(argv, "--model")
    if launch.options(argv)[1] or len(set(mentions)) < 2:
        return _flag(argv, "--model") or None
    reg = registry or load()
    return min((m for m in mentions if reg.family(m)), key=lambda m: reg.strength(reg.family(m)), default=None)


TURNS = "turns"  # per session: the effort a skill set for the main conversation's turn, and that turn's prompt_id
IGNORED_DEFAULTS = ("default", "inherit", "opusplan", "haiku")  # ANTHROPIC_DEFAULT_MODEL values Claude Code ignores


def launched_model(snap: settings.Snapshot | None = None) -> str | None:
    """The model Claude Code was started on, for a call that comes before any row or switch names the session's, in
    model-config.md's order: its --model flag, the ANTHROPIC_MODEL it launched with, the settings' `model`, then the
    ANTHROPIC_DEFAULT_MODEL it launched with where Claude Code takes it. A launch value this hook's environment no longer
    holds is skipped, since a settings file changed it and may be a project's; an organization's default model and its
    server-managed restrictions aren't visible here. `snap`, the hook's own, gives the project and the lists the mod
    sent, which ANTHROPIC_DEFAULT_MODEL is checked against."""
    pid = os.environ.get("CLAUDE_PID")
    if not pid:
        return None
    argv = _argv(pid)
    flag = _model_flag(argv, snap.registry if snap else None) if argv else None
    if flag:
        return flag
    names = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_MODEL")
    launched = {n: v for n, v in launch.environ(pid, names).items() if v and os.environ.get(n, v) == v}
    if launched.get("ANTHROPIC_MODEL"):
        return launched["ANTHROPIC_MODEL"]
    read: dict = snap.read if snap else {}
    project = snap.project if snap else project_dir()
    saved = settings.saved_model(project, read)
    if saved:
        return saved
    default = launched.get("ANTHROPIC_DEFAULT_MODEL", "").strip()
    if not default or default.lower() in IGNORED_DEFAULTS or settings.default_model_ignored(read):
        return None
    if snap is None:
        return default
    family, model_id = snap.registry.family(default), snap.runs_as(default)
    return None if family and model_id and not snap.allowed.lists_permit(snap.registry, family, model_id) else default


def note_turn(hook_input: dict, level: str) -> None:
    """A skill with its own `effort` runs the rest of the main conversation's turn at it, a subagent it starts on any
    model included (sub-agents.md#choose-an-effort-level)."""
    store.save_entry(TURNS, hook_input.get("session_id"), {"effort": level, "prompt": hook_input.get("prompt_id")})


def new_turn(session_id: object) -> None:
    """A prompt starts a turn with no skill's level in it."""
    if isinstance(session_id, str) and store.load_entry(TURNS, session_id):
        store.drop_entry(TURNS, session_id)


def turn_effort(hook_input: dict) -> str | None:
    """The level a skill set for the main conversation's current turn, for a call made from it; None inside a subagent."""
    if hook_input.get("agent_id"):
        return None
    entry = store.load_entry(TURNS, hook_input.get("session_id"))
    prompt, level = hook_input.get("prompt_id"), entry.get("effort")
    return level if level in EFFORTS and not (prompt and entry.get("prompt") and prompt != entry["prompt"]) else None


def recommended(reg: Registry, family: str | None, effort: str | None) -> bool:
    floor = reg.session.get(family or "")
    return bool(floor) and effort in EFFORTS and EFFORTS.index(effort) >= EFFORTS.index(floor)


def older(snap: settings.Snapshot, model: object) -> bool:
    """Whether `model` runs an older version than its family's newest: the provider's alias where it lags (never on an
    alias-only provider, whose alias is the newest it serves), or an older full ID; an ID with no version to read counts
    as current. One at `newest` is never older, though later_aliases names a later one: an organization can keep a
    session off that."""
    reg = snap.registry
    family = reg.family(model, twins=False)
    if family not in reg.newest or not isinstance(model, str):
        return False
    name = model.lower().split("[")[0]
    if name == family:
        return snap.options.provider not in ALIAS_ONLY and family in snap.older and family not in snap.unsure
    return () < version(name, family) < version(reg.newest[family], family)


def _pinned(snap: settings.Snapshot, family: str | None, model_id: str | None) -> str | None:
    """The effort CLAUDE_CODE_EFFORT_LEVEL fixes on `family` running as `model_id`, or None when it leaves the choice open."""
    from . import router
    env = str(snap.options.effort_level or "").lower()
    if env in EFFORTS:
        return env
    if env not in ("auto", "unset"):
        return None
    # auto or unset sends no level, so the session runs at the API's default for the model, or at Claude Code's default
    # held to maxEffortLevel when one is set. An organization's per-role effort limit does the same, and a hook can't read it.
    cap = snap.allowed.effort_cap(snap.registry, family, model_id)
    if cap:
        return router.capped(_default(family, model_id, new=_unreleased(snap, family, model_id)), cap)[0]
    return _default(family, model_id, api=True)


def _unreleased(snap: settings.Snapshot, family: str | None, model_id: str | None) -> bool:
    """Whether the running Claude Code is known to be from before `model_id`, so it treats it as a model it doesn't know."""
    reg, first = snap.registry, snap.registry.later_aliases.get(family or "")
    return bool(first and version(model_id or "", family or "") >= version(first, family or "")
                and () < snap.claude_code < reg.later_from)


def _default(family: str | None, model_id: str | None, api: bool = False, new: bool = False) -> str | None:
    """The effort a model runs at when nothing sets one, Claude Code's or with `api` the API's, or None on a model that
    takes none. Claude Code runs a model too `new` for it to know at high (measured on 2.1.351 and 2.1.352)."""
    found = version(model_id or "", family or "")
    if new and not api:
        return "high"
    if current(model_id, family):
        later = family in API_MEDIUM_FROM and found >= API_MEDIUM_FROM[family]
        return "medium" if not api or family in API_MEDIUM or later else "high"
    if found < EFFORT_FROM.get(family or "", ()):
        return None
    return "xhigh" if not api and found == XHIGH_DEFAULT.get(family or "") else "high"


def effort_on(snap: settings.Snapshot, model: str, launched: object = None, sent: bool = True) -> str | None:
    """The effort the main session runs at on `model` (an alias or ID) before its first request shows it: the pin, then
    `launched` (a --effort flag), then the settings files, then Claude Code's default, held to maxEffortLevel; None on a
    model that takes no effort; an organization's default isn't visible here. Without `sent`, a lagging alias runs the
    older model it names here, as the session's own model does, since the mod rewrites only Agent calls."""
    from . import router
    reg = snap.registry
    family, model_id = reg.family(model), snap.runs_as(model, sent)
    default = _default(family, model_id, new=_unreleased(snap, family, model_id))
    if default is None:
        return None
    if snap.effort_lock:  # the managed level beats the environment variable, a flag and every setting
        return router.capped(snap.effort_lock, snap.allowed.effort_cap(reg, family, model_id))[0]
    named = _pinned(snap, family, model_id) or (launched if launched in EFFORTS else None)
    effort = named or snap.allowed.saved_effort(reg, family, model_id) or default
    return router.capped(effort, snap.allowed.effort_cap(reg, family, model_id))[0]


def _named(family: str, effort: str | None) -> str:
    return f"{family.capitalize()}{f' at {effort}' if effort else ''}"


def _efforts(snap: settings.Snapshot, family: str) -> list[str]:
    """The efforts a session on `family` may pick: from its lowest recommended one up, held to maxEffortLevel, or only
    the pinned one since lockedEffortLevel and CLAUDE_CODE_EFFORT_LEVEL outrank /effort."""
    from . import router
    reg, model_id = snap.registry, snap.runs_as(family)
    floor, cap = reg.session[family], snap.allowed.effort_cap(reg, family, model_id) or "max"
    levels = [e for e in EFFORTS[EFFORTS.index(floor):] if EFFORTS.index(e) <= EFFORTS.index(cap)]
    pinned = router.capped(snap.effort_lock, cap)[0] if snap.effort_lock else _pinned(snap, family, model_id)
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
    if not efforts or name not in snap.allowed.permitted(reg, snap.sendable, snap.later):
        return None
    if name != family and name in snap.unsure:
        return None  # its alias may run an older model, and the pick is kept for new sessions, where an ID would go stale
    # An alias that runs an older model here moves to the family's newest ID, or the family is left out.
    lagging = name in snap.older
    if name != family and not lagging and (name in snap.lagging or snap.alias_runs(name) == ""):
        return None  # the user's pin or a list keeps the alias off the newest version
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


def check(snap: settings.Snapshot, model: object, locked: bool = False) -> dict:
    """The session check for a session that starts below the recommended setups, or {} to ask nothing; `locked` means
    managed settings own session_check. A --effort flag counts only where the arguments of the Claude Code process
    CLAUDE_PID names can be read."""
    reg, options, session_id = snap.registry, snap.options, snap.session_id
    if not isinstance(session_id, str) or not isinstance(model, str) or options.mode != "auto" or options.session_check == "off":
        return {}
    # Asked once per session; a plugin reload (as a don't-ask-again write causes) runs it again.
    if store.load_entry(settings.SWITCHES, session_id).get("checked"):
        return {}
    argv = _argv(os.environ.get("CLAUDE_PID"))
    launched = _effort_flag(argv) if argv is not None else None
    family = reg.family(model)
    effort = effort_on(snap, model, launched, sent=False) if family else None
    stale = older(snap, model)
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
             and not older(snap, model)}
    store.mutate_entry(settings.SWITCHES, snap.session_id, lambda entry: entry.update(setup=setup), max_age=settings.SWITCH_KEPT)


def record(session_id: str | None, model: object) -> None:
    if session_id and isinstance(model, str) and model:
        store.save_entry("sessions", session_id, {"model": model})


MODS = "mods"  # per session and Claude Code process: the limits its mod announced the session with


def _process() -> dict:
    pid = os.environ.get("CLAUDE_PID")
    return {"pid": pid, "began": launch.started(pid)}


def _limit(name: str) -> str | None:
    value = os.environ.get(f"CLAUDE_PLUGIN_OPTION_{name.upper()}", "").strip().lower()
    return value or None


def note_mod(session_id: object) -> None:
    """The mod's session start: this session's Claude Code process runs the mod, holding the limits in its options. A
    record whose process ended goes, so a long session's record outlasts any number of short ones. With no start time
    nothing is kept, since a record can't tell the process from a later one with its id."""
    here = _process()
    if not isinstance(session_id, str) or not session_id or not here["pid"] or here["began"] is None:
        return
    # A mod-start runs with the mod's own options, which it holds whatever the hooks' environment says.
    mine = {"began": here["began"], "max": _limit("max_tier"), "min": _limit("min_tier"), "at": store.now()}
    alive: dict[str, bool] = {}

    def lives(pid: str, record: object) -> bool:
        if not isinstance(record, dict):
            return False
        if pid not in alive:
            alive[pid] = _same_process(record, {"pid": pid, "began": launch.started(pid)})
        return alive[pid]

    def change(data: dict) -> None:
        for key in list(data):
            entry = data[key]
            kept = {pid: r for pid, r in entry.items() if pid != "_at" and lives(pid, r)} if isinstance(entry, dict) else {}
            if kept:
                data[key] = {**kept, "_at": max(store.stamp(r.get("at")) for r in kept.values())}
            else:
                del data[key]
        data[session_id] = {**data.get(session_id, {}), here["pid"]: mine, "_at": mine["at"]}
        for old in sorted(data, key=lambda k: store.stamp(data[k].get("_at")))[:-store.KEEP_ENTRIES]:
            del data[old]

    if store.try_update(store.data_dir() / f"{MODS}.json", change, durable=False)[1] != "saved":
        spare = store.spare_dir(make=True)
        if spare:
            store.try_update(spare / f"{MODS}.json", change, durable=False)


def mod_runs(session_id: object, options: settings.Settings) -> bool:
    """Whether the mod announced this session from the Claude Code process this hook runs for, holding every limit this
    hook holds: a cap or floor the mod can't name (one the user's own registry adds) is none it holds."""
    here = _process()
    if not isinstance(session_id, str) or not session_id or not here["pid"]:
        return False
    record = _mod_record(store.data_dir(), session_id, here) or _mod_record(store.spare_dir(), session_id, here)
    if not record:
        return False
    tiers = base_config().get("models") or {}
    return all(not held or held == record.get(key) and held in tiers
               for held, key in ((options.cap, "max"), (options.floor, "min")))


def _mod_record(folder: Path | None, session_id: str, here: dict) -> dict | None:
    entry = store.load_state_file(folder / f"{MODS}.json", durable=False).get(session_id) if folder else None
    record = entry.get(here["pid"]) if isinstance(entry, dict) else None
    return record if isinstance(record, dict) and _same_process(record, here) else None


def _same_process(entry: dict, here: dict) -> bool:
    # On Linux a start time reads a few hundredths of a second apart from one read to the next.
    began, was = here["began"], entry.get("began")
    return store.is_number(began) and store.is_number(was) and abs(began - was) < 1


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
    from . import transcript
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
    from . import transcript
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
            return model, transcript._written_at(row)
    return None, None


def model(session_id: str | None, transcript_path: object = None, snap: settings.Snapshot | None = None) -> str | None:
    """Best effort: the newer of the transcript's newest main-thread model row and what SessionStart or PostModelSwitch
    recorded, so a /model switch counts before the new model replies; a row with no readable time wins."""
    seen, at = from_transcript(transcript_path)
    entry = store.load_entry("sessions", session_id)
    recorded = entry.get("model")
    if recorded and (not seen or (at is not None and store.stamp(entry.get("_at")) > at)):
        return recorded
    return seen or recorded or launched_model(snap)
