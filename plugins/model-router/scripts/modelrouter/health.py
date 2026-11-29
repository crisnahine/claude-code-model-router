"""What the router has seen of each model: model errors and substitutions in; whether a model is
healthy, what it last ran as and why it is routed around out.

The record lives in state.json under "health", keyed by model name, and under "health.<provider>" for a session
on another provider: a model one provider can't serve says nothing of the next."""
from __future__ import annotations

import re
from typing import Any, Callable

from . import store

# Claude Code remembers a model the account can't invoke for up to a day (https://code.claude.com/docs/en/amazon-bedrock.md).
OUTAGE = 86400
# The hooks page calls the error text display text, so only the API's error type identifiers count, never its wording.
MODEL_ERROR = re.compile(r"\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b")
# How Claude Code shows a provider's 403 or 401, which is also how it refuses a model ID the account hasn't enabled
# (https://code.claude.com/docs/en/errors.md). It strikes only a full ID the router chose, never an alias.
REFUSED = re.compile(r"\b(?:AWS|Google Cloud|Microsoft Foundry) authentication failed\b")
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


def is_model_error(error: object, interrupted: object = False) -> bool:
    text = str(error or "")
    return not interrupted and UNKNOWN_AGENT not in text and bool(MODEL_ERROR.search(text))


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
    """The error type identifier or provider refusal in an error's text. The rest is display text, which can quote a
    model ID a repository's settings chose, and `models` prints the cause."""
    found = MODEL_ERROR.search(error) or REFUSED.search(error)
    return found.group(0) if found else "a model error"


def _strike(info: dict, strikes: int, error: str) -> None:
    info["fail"] = int(store.stamp(info.get("fail"))) + 1
    info["last_error"] = _cause(error)
    if info["fail"] >= strikes:
        _route_around(info, info["last_error"])


def failed(name: str, error: str, newest: bool = False, provider: str | None = None) -> int:
    """A call on this model failed in a way that points at the model itself. The second
    time, it is routed around; a newest ID gets one strike. After an outage, one more is enough."""
    return int(store.stamp(_edit(name, lambda info: _strike(info, 1 if newest else 2, error), provider).get("fail")))


def ran(name: str | None, ran_as: object, ran_family: str | None, forced: bool, swapped: bool = False,
        untouched: str | None = None, provider: str | None = None) -> None:
    """We asked for `name`; Claude Code reports the model that really ran. Under the force
    setting every agent runs on the forced model, which isn't a substitution, and a run that
    swapped models mid-run says nothing about either model. A run on the model the call would
    have had untouched is a pick that never arrived (a mod answer that timed out or lost to a
    later mod), not a substitution."""
    if forced or swapped or not name or not ran_family:
        return
    if ran_family == name:
        info = load(provider)._info(name)
        if (info.get("last_model") != ran_as or info.get("fail") or info.get("substituted")
                or info.get("unavailable_until")):
            _edit(name, lambda i: i.update(last_model=ran_as, fail=0, substituted=0, unavailable_until=0), provider)
        return
    if ran_family == untouched:
        return

    def change(info: dict) -> None:
        info["substituted"] = int(store.stamp(info.get("substituted"))) + 1
        info["substituted_by"] = ran_as
        if info["substituted"] >= 2:
            _route_around(info, f"ran as {ran_as} instead")
    _edit(name, change, provider)


def forget() -> tuple[bool, str]:
    """Drop the whole record, every provider's. Returns whether one was removed and the state file's status."""
    removed: list = []
    status = store.try_update(store.state_path(), lambda state: removed.extend(
        state.pop(key) for key in [k for k in state if k == "health" or k.startswith("health.")]))[1]
    return any(removed), status
