"""What the router has seen of each model, kept in state.json under "health" (and "health.<provider>" per provider, since
a model one provider can't serve says nothing of the next)."""
from __future__ import annotations

import re
from typing import Any, Callable

from . import store

# Claude Code remembers a model the account can't invoke for up to a day (https://code.claude.com/docs/en/amazon-bedrock.md).
OUTAGE = 86400
# The hooks page calls the error text display text, so only the API's error type identifiers count, never its wording.
MODEL_ERROR = re.compile(r"\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b")
# A provider refusing a model ID the account hasn't enabled. An expired AWS token or a rejected Foundry credential shows
# the same "authentication failed", so AWS counts only with Bedrock's model access answer and Foundry not at all
# (https://code.claude.com/docs/en/errors.md). It strikes only a full ID the router chose, never an alias.
REFUSED = re.compile(r"\b(?:Google Cloud authentication failed\b"
                     r"|AWS authentication failed\b(?=.*?(?:enable th(?:is|e) model|specified model ID)))", re.S)
# Claude Code's unknown-agent-type error echoes the type and every agent's name, and comes before any model request.
UNKNOWN_AGENT = "not found. Available agents:"


def _key(provider: str | None) -> str:
    return f"health.{provider}" if provider else "health"


class Health:
    def __init__(self, table: Any = None, provider: str | None = None) -> None:
        self._table = table if isinstance(table, dict) else {}
        self._provider = provider
        self._clamps: dict[str, float] = {}

    def _info(self, name: str) -> dict:
        info = self._table.get(name)
        return info if isinstance(info, dict) else {}

    def healthy(self, name: str) -> bool:
        info = self._info(name)
        now, until = store.now(), store.stamp(info.get("unavailable_until"))
        latest = now + OUTAGE
        if until > latest:
            # A clock moved back would stretch the outage: it lasts at most a day from now.
            # Reading writes nothing; settle() shortens the stored record.
            self._clamps.setdefault(name, latest)
        return min(until, self._clamps.get(name, until)) <= now

    def settle(self) -> None:
        """Write the shortened outages that reads found, so each ends on the day it was clamped to."""
        for name, latest in list(self._clamps.items()):
            _clamp(name, latest, self._provider)
            del self._clamps[name]

    def has_alias(self, name: str) -> bool:
        return isinstance(self._info(name).get("alias"), dict)

    def alias_older(self, name: str, where: str) -> bool | None:
        """Whether `name`'s alias last ran an older model than it can at `where` (`Snapshot._where`), or None with no run
        there; a yes holds for a day, since the account can get the later one."""
        seen = self._info(name).get("alias")
        if not isinstance(seen, dict) or seen.get("where") != where or not isinstance(seen.get("older"), bool):
            return None
        if seen["older"] and not 0 <= store.now() - store.stamp(seen.get("at")) <= OUTAGE:
            return None
        return seen["older"]

    def alias_behind(self, name: str, where: str) -> bool:
        """Whether a run on `name`'s alias at `where`, a day ago at most, was on a version older than the registry's newest."""
        return where in _held(self._info(name))

    def last_ran_as(self, name: str) -> str | None:
        last = self._info(name).get("last_model")
        return last if isinstance(last, str) and last else None

    def why_routed_around(self, name: str) -> str | None:
        if self.healthy(name):
            return None
        info = self._info(name)
        return str(info.get("why") or info.get("last_error") or "calls failed with a model error")


def load(provider: str | None = None) -> Health:
    return Health(store.load_state().get(_key(provider)), provider)


def is_model_error(error: object) -> bool:
    text = str(error or "")
    return UNKNOWN_AGENT not in text and bool(MODEL_ERROR.search(text))


def is_refusal(error: object) -> bool:
    """A model error, or the provider refusing the request, as a sent full ID can be refused."""
    text = str(error or "")
    return is_model_error(text) or UNKNOWN_AGENT not in text and bool(REFUSED.search(text))


def _edit(name: str, change: Callable[[dict], Any], provider: str | None = None) -> dict:
    result: dict = {}

    def apply(state: dict) -> None:
        table = state.get(_key(provider)) if isinstance(state.get(_key(provider)), dict) else {}
        info = table.get(name) if isinstance(table.get(name), dict) else {}
        change(info)
        table[name] = info
        state[_key(provider)] = table
        result.update(info)

    store.update_state(apply)
    return result


def _clamp(name: str, latest: float, provider: str | None = None) -> None:
    """Shorten a far-future outage to `latest`, if it is still that long once the lock is held."""
    def change(state: dict) -> None:
        table = state.get(_key(provider))
        info = table.get(name) if isinstance(table, dict) else None
        if isinstance(info, dict) and store.stamp(info.get("unavailable_until")) > latest:
            info["unavailable_until"] = latest

    store.update_state(change)


def _route_around(info: dict, why: str) -> None:
    if store.stamp(info.get("unavailable_until")) > store.now():
        return  # parallel failures of one outage must not stretch it or change its cause
    info["unavailable_until"] = store.now() + OUTAGE
    info["why"] = why


def _cause(error: str) -> str:
    """The error type identifier or provider refusal in an error's text; the rest is display text, which can quote a
    model ID a repository's settings chose."""
    found = MODEL_ERROR.search(error) or REFUSED.search(error)
    return found.group(0) if found else "a model error"


def _strike(info: dict, strikes: int, error: str) -> None:
    info["fail"] = int(store.stamp(info.get("fail"))) + 1
    info["last_error"] = _cause(error)
    if info["fail"] >= strikes:
        _route_around(info, info["last_error"])


def failed(name: str, error: str, newest: bool = False, provider: str | None = None) -> int:
    """A call on this model failed in a way that points at the model itself: the second time it is routed around, a
    newest ID gets one strike, and after an outage one more is enough."""
    return int(store.stamp(_edit(name, lambda info: _strike(info, 1 if newest else 2, error), provider).get("fail")))


def ran(name: str | None, ran_as: object, ran_family: str | None, forced: bool, swapped: bool = False,
        untouched: str | None = None, provider: str | None = None) -> None:
    """We asked for `name`; Claude Code reports the model that really ran."""
    # Force runs every agent on the forced model, and a swapped run says nothing about either model.
    if forced or swapped or not name or not ran_family:
        return
    if ran_family == name:
        info = load(provider)._info(name)
        if (info.get("last_model") != ran_as or info.get("fail") or info.get("substituted")
                or info.get("unavailable_until")):
            _edit(name, lambda i: i.update(last_model=ran_as, fail=0, substituted=0, unavailable_until=0), provider)
        return
    if ran_family == untouched:  # a pick that never arrived (a mod answer that timed out or lost to a later mod)
        return

    def change(info: dict) -> None:
        info["substituted"] = int(store.stamp(info.get("substituted"))) + 1
        info["substituted_by"] = ran_as
        if info["substituted"] >= 2:
            _route_around(info, f"ran as {ran_as} instead")
    _edit(name, change, provider)


def saw_alias(name: str, older: bool, where: str, provider: str | None = None) -> None:
    """A run on `name`'s alias showed whether it is `older` than the alias can run at `where`."""
    _edit(name, lambda info: info.update(alias={"older": older, "where": where, "at": store.now()}), provider)


def _held(info: dict) -> dict[str, float]:
    """Where a run of the last day showed the alias on an older version, each with its time."""
    seen, now = info.get("behind"), store.now()
    return {where: at for where, at in seen.items() if 0 <= now - store.stamp(at) <= OUTAGE} if isinstance(seen, dict) else {}


def saw_behind(name: str, behind: bool, where: str, provider: str | None = None) -> None:
    """A run on `name`'s alias showed whether it is on a version older than the registry's newest at `where`."""
    def change(info: dict) -> None:
        info["behind"] = {**_held(info), where: store.now()}
        if not behind:
            del info["behind"][where]
    _edit(name, change, provider)


def forget() -> tuple[bool, str]:
    """Drop the whole record, every provider's; returns whether one was removed and the state file's status."""
    removed: list = []
    status = store.try_update(store.state_path(), lambda state: removed.extend(
        state.pop(key) for key in [k for k in state if k == "health" or k.startswith("health.")]))[1]
    return any(removed), status
