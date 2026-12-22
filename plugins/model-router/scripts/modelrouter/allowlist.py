"""Which registry models availableModels and deniedModels leave open, the effort cap maxEffortLevel sets for each, the
effort a settings file saves for one, and the level managed settings lock; without the mod's layers no list applies here."""
from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from . import config as cfg, store
from .config import EFFORTS, current, project_dir, version
from .registry import Registry

SOURCES = ("policy", "user", "project", "local", "flag")
# Settings precedence, highest first (https://code.claude.com/docs/en/settings.md#settings-precedence).
PRECEDENCE = ("policy", "flag", "local", "project", "user")
MODE_ALIASES = ("best", "opusplan", "default")  # aliases with no family of their own
# Where a blocked family alias moves to the newest permitted version (https://code.claude.com/docs/en/model-config.md).
# None is the Anthropic API.
SUBSTITUTING = (None, "anthropic_aws")
# Where live requests showed it move to a listed version too, from the user's own pin on the first three only.
PIN_MOVING = (*SUBSTITUTING, "anthropic_google_cloud")
MOVING = (*PIN_MOVING, "bedrock", "mantle", "vertex", "foundry")
MANTLE_OLDEST = {"opus": (4, 7), "sonnet": (5,)}  # the oldest versions Mantle moves these to
MAX_ENTRIES = 200
MAX_CHARS = 200
# effortLevel and lockedEffortLevel take no "max"; maxEffortLevel takes all five (https://code.claude.com/docs/en/model-config.md).
KEY_EFFORTS = {"maxEffortLevel": EFFORTS, "effortLevel": EFFORTS[:4], "lockedEffortLevel": EFFORTS[:4]}


def _entries(raw: list) -> list[str]:
    """An allow list cut to the cap: fewer entries allow less, so a cut is the safe direction."""
    found = (e.strip() for e in raw if isinstance(e, str))
    return [e for e in found if 0 < len(e) <= MAX_CHARS][:MAX_ENTRIES]


def _denied(raw: list) -> list[str] | None:
    """A deny list as it is, or None when it is over the cap: a cut would let a denied model through."""
    found = [e for e in (e.strip() for e in raw if isinstance(e, str)) if e]
    return None if len(found) > MAX_ENTRIES or any(len(e) > MAX_CHARS for e in found) else found


def _caps(raw: object) -> dict[str, dict]:
    """modelSettings cut to each model's maxEffortLevel and effortLevel."""
    found = ((k, {f: v[f] for f in ("maxEffortLevel", "effortLevel") if v.get(f) in KEY_EFFORTS[f]})
             for k, v in raw.items() if isinstance(v, dict)) if isinstance(raw, dict) else ()
    return dict([(k, v) for k, v in found if v and 0 < len(k) <= MAX_CHARS][:MAX_ENTRIES])


def _layer(raw: object, policy: bool = False) -> dict:
    """One source cut to the keys the mod sends, each right-shaped; a bad key counts as unset, but a deny list over the
    cap or a non-list policy key marks the layer "unreadable", since dropping it would drop a deny."""
    if not isinstance(raw, dict):
        return {}
    layer: dict = {}
    if policy and any(key in raw and not isinstance(raw[key], list) for key in ("availableModels", "deniedModels")):
        layer["unreadable"] = True
    if isinstance(raw.get("availableModels"), list):
        layer["availableModels"] = _entries(raw["availableModels"])
    if isinstance(raw.get("deniedModels"), list):
        denied = _denied(raw["deniedModels"])
        if denied is None:
            layer["unreadable"] = True
        else:
            layer["deniedModels"] = denied
    if raw.get("unreadable") is True:
        layer["unreadable"] = True
    if isinstance(raw.get("fallbackModel"), list):
        layer["fallbackModel"] = _entries(raw["fallbackModel"])
    if raw.get("availableModelsMatch") == "exact":  # the one value read
        layer["availableModelsMatch"] = "exact"
    if isinstance(raw.get("modelOverrides"), (dict, bool)):
        layer["modelOverrides"] = bool(raw["modelOverrides"])
    # Claude Code matches a key as written, so one with a capital or a space, or without its date, maps nothing.
    ids = raw.get("modelOverrides") if isinstance(raw.get("modelOverrides"), dict) else raw.get("overrideIds")
    if isinstance(ids, dict):
        layer["overrideIds"] = {k: v.strip() for k, v in ids.items() if isinstance(k, str) and isinstance(v, str)
                                and k == cfg.full_id(k.strip().lower()) and k and v.strip()}
    for key in KEY_EFFORTS:
        if raw.get(key) in KEY_EFFORTS[key] and (policy or key != "lockedEffortLevel"):  # only managed settings lock
            layer[key] = raw[key]
    if caps := _caps(raw.get("modelSettings")):
        layer["modelSettings"] = caps
    return layer


def _layers(raw: object) -> dict[str, dict]:
    """The sources present in `raw`, cleaned. A source that is not there is left out."""
    raw = raw if isinstance(raw, dict) else {}
    return {source: _layer(raw[source], source == "policy") for source in SOURCES if source in raw}


def _blocked_family(reg: Registry, entry: str) -> str | None:
    """The registry model a deny entry blocks whole: one naming the family with no version; a version blocks that model only."""
    e = _bare(entry)
    if e in MODE_ALIASES:
        return None
    if e in reg.models:
        return e
    return None if any(c.isdigit() for c in e) else reg.family(e, twins=False)


def _covers(reg: Registry, key: str, name: str | None, model_id: str | None) -> bool:
    """Whether the modelSettings entry `key` applies to family `name` running as `model_id`: Claude Code keys an entry by
    the model's canonical ID, so one for another version doesn't apply, and with no version known each one of the family does."""
    if not name or reg.family(key, twins=False) != name:
        return False
    ran, own = version(model_id or "", name), version(key, name)
    return not ran or not own or own == ran


def _bare(entry: str) -> str:
    return entry.strip().lower().split("[")[0]


def _pin(name: str) -> str | None:
    """The ID ANTHROPIC_DEFAULT_<FAMILY>_MODEL gives family `name`."""
    return os.environ.get(f"ANTHROPIC_DEFAULT_{name.upper()}_MODEL")


def _claude_form(entry: str) -> str:
    """A provider's own ID, such as us.anthropic.claude-opus-4-6-v1:0 or a profile ARN, in the Claude API form."""
    plain = re.sub(r"-v\d+(:\d+)?$", "", entry.rpartition("/")[2].rpartition("anthropic.")[2])
    # Sonnet 4's own ID is claude-sonnet-4 and a date: without the date it would stand for 4.5 and 4.6 too.
    return re.sub(r"(-\d{1,2}-\d{1,2})[-@]20\d{6}$", r"\1", plain)


def _prefix(model_id: str) -> str:
    """A Bedrock ID's own prefix, such as `us.`, a profile ARN's too; "" for one that shows none."""
    return model_id.lower().rpartition("/")[2].partition("anthropic.")[0] if "anthropic." in model_id.lower() else ""


def _effective(reg: Registry, entries: tuple[str, ...]) -> tuple[str, ...]:
    """An allow list as Claude Code applies it: an entry naming a version (a digit, or a `claude-` or provider prefix)
    turns off the entry naming its family."""
    plain = set(reg.models) | set(reg.aliases)
    specific = {reg.family(e, twins=False) for e in entries
                if _bare(e) not in plain and re.search(r"\d|^claude-|^[\w-]+[./]", _bare(e))} - {None}
    return tuple(e for e in entries if _bare(e) not in specific)


@dataclass(frozen=True)
class Allowlist:
    allow: tuple[str, ...] | None  # None: no source set availableModels
    deny: tuple[str, ...] | None
    exact: bool  # availableModelsMatch is "exact"
    overrides: bool  # some source sets modelOverrides and its map wasn't sent
    effort_caps: tuple[dict, ...] = ()  # each source's maxEffortLevel and modelSettings caps
    provider: str | None = None  # settings.provider: whether a blocked alias moves to a permitted version
    efforts: tuple[tuple[str, dict], ...] = ()  # each source and its layer, in PRECEDENCE order
    ids: tuple[tuple[str, str], ...] = ()  # modelOverrides of every source, a key the higher source sets taking its value
    sent: tuple[str, ...] = ()  # the sources the mod sent a layer for

    def permitted(self, reg: Registry, sendable: frozenset = frozenset(),
                  ids: Mapping[str, str] | None = None) -> set[str]:
        """Registry models the lists leave open: an allow entry opens its family (claude-opus-4-6 permits opus), or the one
        whose ANTHROPIC_DEFAULT_<FAMILY>_MODEL or modelOverrides target it equals. `Snapshot.alias_runs` says which version
        runs there. A deny entry closes a family, and where the alias doesn't move, the one whose alias runs the version it
        names: that in `ids` (`Snapshot.list_ids`), the user's pin, else the provider's own."""
        names = set(reg.models)
        if self.allow is not None:
            names &= {reg.family(e, twins=False) for e in _effective(reg, self.allow)} | set(self._native(reg)) | self._pinned(reg)
        if self.deny is not None:
            blocked = {_blocked_family(reg, e) for e in self.deny} - {None}
            # A project's model that resolves to a blocked family, such as `best`, goes with it.
            names = {n for n in names if reg.family(n) not in blocked}
        if self.provider in SUBSTITUTING:
            return names
        known, denied = ids or {}, replace(self, allow=None)
        older = reg.older_aliases.get(self.provider or "") or {}

        def runs(name: str) -> str:
            pin = (_pin(name) or "").strip().lower()
            moves = self.provider in PIN_MOVING and not denied.lists_permit(reg, name, pin)
            return known.get(name) or (pin if pin and not moves else older.get(name, reg.newest[name]))
        return {n for n in names if n not in reg.newest or n in sendable or denied.lists_permit(reg, n, runs(n))}

    def _pinned(self, reg: Registry) -> set[str]:
        """The families whose ANTHROPIC_DEFAULT_<FAMILY>_MODEL is an allow entry, or a name modelOverrides runs one of their
        models as."""
        mapped = {reg.family(i, twins=False) for i, own in self.ids if self._lists(own)} - {None}
        return mapped | {n for n in reg.models if self._lists(_pin(n))}

    def _lists(self, name: str | None) -> bool:
        """Whether `name`, a name the user's own settings give a model, is an allow entry as a whole."""
        return bool(name) and _bare(name) in map(_bare, self.allow or ())

    def alias_runs(self, reg: Registry, name: str, runs: str, later: bool, near: str) -> str:
        """The ID family `name`'s alias runs where it, or the user's pin, resolves to `runs`: that ID where the lists permit it,
        else the version Claude Code moves the alias to (`blocked_aliases` in models.json), or "" where the call runs on `near`,
        the conversation's model. `later` is a Claude Code from `later_from` on."""
        if self.allow is None and not self.deny:
            return runs
        if _pin(name):
            if self.lists_permit(reg, name, runs.strip().lower()):
                return runs
            if self.provider not in PIN_MOVING:
                return ""
            runs = later and reg.later_aliases.get(name) or reg.newest.get(name, "")
        ids = [runs]
        # Bedrock moves a `sonnet` that runs Sonnet 4.5 nowhere, and from `later_from` on to an exact version an entry names.
        if self.provider in MOVING and not (self.provider == "bedrock" and name in reg.later_aliases
                                            and version(runs, name) < version(reg.newest.get(name, ""), name)):
            oldest = MANTLE_OLDEST.get(name, ()) if self.provider == "mantle" else ()
            ids += [i for i in reg.blocked_aliases.get(name, ()) if version(i, name) >= oldest]
        if self.provider == "mantle" and later:  # the alias asks for this one, which Mantle may not serve
            ids.append(reg.later_aliases.get(name, ""))
        if self.provider == "bedrock" and later:
            found = self._native(reg, _prefix(near)).get(name, ())
            ids += [f"claude-{name}-" + "-".join(map(str, v)) for v in sorted(found, reverse=True) if len(v) > 1]
            ids += sorted((i for i, _ in self.ids if reg.family(i, twins=False) == name), key=lambda i: version(i, name), reverse=True)
        # On the Claude API a listed modelOverrides target opens a version the alias moves to only as a dated ID of the family.
        moved = replace(self, ids=tuple((i, own) for i, own in self.ids if cfg.dated(own) and reg.family(own) == name)) \
            if self.provider in PIN_MOVING else self
        return next((i for n, i in enumerate(ids) if i and (moved if n or _pin(name) else self).alias_permits(reg, name, i, near)), "")

    def _as_checked(self, reg: Registry, name: str, near: str) -> tuple[str, ...]:
        """The allow entries that can match the ID an alias of family `name` runs, in the Claude API form. Claude Code checks the
        provider's own ID: on Bedrock one with the prefix of `near`, on Mantle `anthropic.` and the ID, on Agent Platform one
        with a date before 4.6."""
        plain, kept = set(reg.models) | set(reg.aliases), []
        for entry in _effective(reg, self.allow or ()):
            own, found = self._own_form(entry), version(entry, name)
            if _bare(entry) in plain:
                matches = True
            elif self.provider == "bedrock":
                matches = own and _prefix(near) in ("", _prefix(entry))
            elif self.provider == "mantle":
                matches = _bare(entry).startswith("anthropic.")
            elif self.provider == "vertex":
                matches = own or not (len(found) == 2 and found < (4, 6))
            elif self.provider == "foundry":  # the alias asks for an undated ID, which no dated entry matches
                matches = not own and not re.search(r"-20\d{6}$", _bare(entry))
            else:
                matches = not own
            if matches:
                kept.append(_claude_form(_bare(entry)))
        return tuple(kept)

    def own_id(self, reg: Registry, name: str, model_id: str, near: str) -> str | None:
        """The allow entry that names `model_id` in the provider's own form under the prefix of `near`, the conversation's
        model; where that shows none, the only such entry. One that names its major version alone gets the minor one."""
        asked, found = version(model_id, name), []
        for entry in map(str.strip, self.allow or ()):
            if self._own_form(entry) and reg.family(entry, twins=False) == name:
                major = not self.exact and len(asked) == 2 and entry.lower().endswith(f"claude-{name}-{asked[0]}")
                if major or version(entry, name) == asked:
                    found.append(f"{entry}-{asked[1]}" if major else entry)
        prefix = _prefix(near)
        found = [e for e in found if _prefix(e) == prefix] if prefix else found if len(found) == 1 else []
        denied = replace(self, allow=None)
        return next((e for e in found if denied.lists_permit(reg, name, model_id) and denied.lists_permit(reg, name, e.lower())), None)

    @staticmethod
    def _own_form(entry: str) -> bool:
        return bool(re.search(r"^[\w-]+[.:/]|@", entry.strip()))

    def _native(self, reg: Registry, prefix: str = "") -> dict[str | None, set[tuple[int, ...]]]:
        """Each family an allow entry names by a provider's own ID, such as us.anthropic.claude-opus-5-5, and the versions;
        only those under a Bedrock `prefix`, where one is given."""
        found: dict[str | None, set[tuple[int, ...]]] = {}
        for entry in self.allow or ():
            if self._own_form(entry) and prefix in ("", _prefix(entry)) and (family := reg.family(entry, twins=False)):
                found.setdefault(family, set()).add(version(entry, family))
        return found

    def alias_permits(self, reg: Registry, name: str, model_id: str, near: str) -> bool:
        """Whether the lists let family `name`'s alias run `model_id` in a conversation on `near`: a modelOverrides target that
        is an allow entry opens its model too, and so does an entry in the Claude API form for a model with an override."""
        given = dict(self.ids).get(cfg.full_id(model_id), "")
        if self._lists(given):
            return self._undenied(reg, name, model_id, given)
        if (self.allow is None or given) and self.lists_permit(reg, name, model_id):
            return True
        return self.allow is not None and replace(self, allow=self._as_checked(reg, name, near)).lists_permit(reg, name, model_id)

    def target_permits(self, reg: Registry, name: str, model_id: str, given: str) -> bool:
        """Whether the lists name `given`, what modelOverrides runs `model_id` of family `name` as, and deny neither."""
        return self._lists(given) and self._undenied(reg, name, model_id, given)

    def _undenied(self, reg: Registry, name: str, *names: str) -> bool:
        """Whether deniedModels leaves open every one of `names`, each a name of one model of family `name`. One that holds no
        Claude ID, such as a deployment's, is closed only by an entry that names it whole."""
        denied, whole = replace(self, allow=None), set(map(_bare, self.deny or ()))
        return all(denied.lists_permit(reg, name, n.lower()) if "claude-" in n.lower() else _bare(n) not in whole for n in names)

    def step_permits(self, reg: Registry, name: str, model_id: str, near: str, given: str | None) -> bool:
        """Whether a `turn.step` hook can name family `name`'s alias where it asks for `model_id`. Claude Code moves no alias
        there. It checks the name the user's own pin or modelOverrides gives (`given`) whole, a modelOverrides one by the bare
        family too, and a deny of `model_id` or of `given` closes it. Beside a managed list a modelOverrides name counts only
        where a listed family's name stands alone in it (measured on 2.1.354 and 2.1.355)."""
        if self.allow is None or self._lists(given):
            return self._undenied(reg, name, model_id, given or model_id)
        if given is None:
            return replace(self, ids=()).alias_permits(reg, name, model_id, near)
        if given.lower() == model_id:  # a pin, which no override moves here and no entry in another form matches
            return self.lists_permit(reg, name, model_id)
        families = set(map(_bare, _effective(reg, self.allow)))
        if "availableModels" in (dict(self.efforts).get("policy") or {}) and families.isdisjoint(re.split(r"[^a-z0-9]+", given.lower())):
            return False
        return name in families and self._undenied(reg, name, model_id, given or model_id)

    def lists_permit(self, reg: Registry, name: str, model_id: str) -> bool:
        """Whether availableModels and deniedModels let the full ID `model_id` of family `name` run."""
        own = reg.family(model_id, twins=False) == name  # a twin's ID isn't in its family's name to Claude Code

        def names(entries: Iterable[str], prefix: bool, asked: str) -> bool:
            # Past an entry and a hyphen, prefix mode takes any ID and exact mode only the entry's dated one.
            return any(e == asked or own and e == name
                       or asked.startswith(e + "-") and (prefix or re.fullmatch(r"\d{8}", asked[len(e) + 1:]))
                       for e in entries)

        bare = model_id.split("[")[0]  # both lists drop a [1m] suffix from the entry and the request
        if self.allow is not None and not names((e.lower().split("[")[0] for e in _effective(reg, self.allow)), not self.exact, bare):
            return False
        denied = {form for e in map(_bare, self.deny or ()) for form in (e, _claude_form(e))}
        return not any(names(denied, True, asked) for asked in (bare, _claude_form(bare)))

    def permits_id(self, reg: Registry, name: str, model_id: str) -> bool:
        """Whether the full ID of family `name` may be sent: the lists let it run and modelOverrides doesn't rule it out."""
        return self.lists_permit(reg, name, model_id) and not self.maps_other(reg, name, model_id)

    def maps_other(self, reg: Registry, name: str, model_id: str) -> bool:
        """Whether modelOverrides, which Claude Code applies to the ID itself, maps family `name` and leaves `model_id` out or
        runs it on an older version: the user chose what that family runs. True too where the maps weren't sent."""
        if self.overrides:
            return True
        ids, asked = dict(self.ids), cfg.full_id(model_id)
        if asked not in ids:
            return any(reg.family(key, twins=False) == name for key in ids)
        return () < version(ids[asked], name) < version(model_id, name)

    def effort_cap(self, reg: Registry, name: str | None, model_id: str | None = None) -> str | None:
        """The highest effort `name`'s family may run at as `model_id`, or None: the lowest cap of any source, where its
        modelSettings entry replaces its top-level one and "max" sets none."""
        found = []
        for layer in self.effort_caps:
            own = [v["maxEffortLevel"] for k, v in (layer.get("modelSettings") or {}).items()
                   if "maxEffortLevel" in v and _covers(reg, k, name, model_id)]
            cap = max(own, key=EFFORTS.index) if own else layer.get("maxEffortLevel")
            if cap in EFFORTS and cap != "max":
                found.append(cap)
        return min(found, key=EFFORTS.index) if found else None

    def locked_effort(self) -> str | None:
        """The level managed settings lock every request to, before any maxEffortLevel cap holds it, or None."""
        return next((layer.get("lockedEffortLevel") for source, layer in self.efforts if source == "policy"), None)

    def saved_effort(self, reg: Registry, name: str | None, model_id: str | None = None) -> str | None:
        """The effort the settings files set for `name`'s family running as `model_id`: the first source in precedence
        order with a level for that model, else a top-level one."""
        for source, layer in self.efforts:
            own = [v["effortLevel"] for k, v in (layer.get("modelSettings") or {}).items()
                   if "effortLevel" in v and _covers(reg, k, name, model_id)]
            top = layer.get("effortLevel") if source != "user" or not current(model_id, name) else None
            if own or top:
                return max(own, key=EFFORTS.index) if own else top
        return None


def from_layers(layers: dict, provider: str | None = None) -> Allowlist:
    """availableModels as Claude Code applies it: a policy list applies alone, else the user, project, local and flag
    lists concatenate; deniedModels and availableModelsMatch count only in policy."""
    cleaned = _layers(layers)
    layers = {s: cleaned.get(s, {}) for s in SOURCES}
    policy = layers["policy"]
    if policy.get("unreadable"):
        policy = {"availableModels": []}  # a policy we can't trust leaves nothing open
    exact = policy.get("availableModelsMatch") == "exact"

    def joined(sources: tuple[str, ...]) -> tuple[str, ...] | None:
        found = policy.get("availableModels")
        if found is None:
            lists = [layers[s]["availableModels"] for s in sources if "availableModels" in layers[s]]
            found = sum(lists, []) if lists else None
        if exact and found is not None:
            found = [e for e in found if e.lower().split("[")[0] not in MODE_ALIASES]
        return None if found is None else tuple(found)
    deny = policy.get("deniedModels")
    return Allowlist(allow=joined(SOURCES[1:]), deny=None if deny is None else tuple(deny), exact=exact,
                     overrides=any(layer.get("modelOverrides") and "overrideIds" not in layer for layer in layers.values()),
                     effort_caps=tuple(layer for layer in layers.values()
                                       if "maxEffortLevel" in layer or "modelSettings" in layer),
                     provider=provider, efforts=tuple((s, layers[s]) for s in PRECEDENCE), sent=tuple(cleaned),
                     ids=tuple({k: v for s in reversed(PRECEDENCE) for k, v in layers[s].get("overrideIds", {}).items()}.items()))


def remember(session_id: str | None, sent: object) -> dict[str, dict] | None:
    """Clean the mod's `settings` payload and keep it for later hooks; None when the mod sent no layers (a source it left
    out failed to read)."""
    layers, stored = _sent(session_id, sent)
    if layers is None:
        return None
    try:
        if session_id and layers != stored:
            store.save_entry("allowlist", session_id, {"layers": layers, "project": str(project_dir())})
    except Exception:
        pass  # these layers still answer this call
    return layers


def _stored(session_id: str | None) -> dict[str, dict]:
    try:
        return _layers(store.load_entry("allowlist", session_id).get("layers"))
    except Exception:
        return {}


def _sent(session_id: str | None, sent: object) -> tuple[dict[str, dict] | None, dict[str, dict]]:
    """The layers the mod sent over the session's stored ones, None when it sent none, and the stored ones."""
    stored = _stored(session_id)
    return ({**stored, **_layers(sent)} if isinstance(sent, dict) else None), stored  # a source left out keeps what it last sent


def _latest() -> dict[str, dict]:
    """The layers the most recent session in this project sent, for a skill command with no session id; none when no
    session here sent any."""
    try:
        entries = [e for e in store.load_state_file(store.data_dir() / "allowlist.json", durable=False).values() if isinstance(e, dict)]
        here = [e for e in entries if e.get("project") == str(project_dir())]
        return _layers(max(here, key=lambda e: store.stamp(e.get("_at")), default={}).get("layers"))
    except Exception:
        return {}


def read(session_id: str | None, sent: object = None, provider: str | None = None) -> Allowlist:
    """Each source from the layers sent now, else the latest the session sent, else no list; reading stores nothing, the
    mod's hooks call `remember`."""
    layers, stored = _sent(session_id, sent)
    if layers is None and not session_id:
        stored = _latest()
    return from_layers(stored if layers is None else layers, provider)
