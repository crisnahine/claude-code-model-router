"""Rules that say who may call a route, and the check that applies them.

A rule reaches a route in one of three ways: from a decorator on the handler, from the default of the route's group, or from
config/access*.json. `rules_for` picks.
"""
import functools
import logging

from hire.http import Forbidden, Unauthorized

log = logging.getLogger("hire.access")


class Rule:
    """kind is "everyone", "signed-in", "permission" or "role". For the last two, one of `names` is enough."""

    def __init__(self, kind, names=()):
        self.kind = kind
        self.names = tuple(names)

    def allows(self, caller):
        if self.kind == "everyone":
            return True
        if not caller.signed_in:
            return False
        if self.kind == "signed-in":
            return True
        if self.kind == "role":
            return caller.role in self.names
        return any(caller.can(name) for name in self.names)

    def __repr__(self):
        return f"Rule({self.kind}{': ' + ', '.join(self.names) if self.names else ''})"


EVERYONE = Rule("everyone")
SIGNED_IN = Rule("signed-in")


def permission(*names):
    return Rule("permission", names)


def _carry(rule):
    def decorate(handler):
        @functools.wraps(handler)
        def carrying(request, **params):
            return handler(request, **params)
        carrying.rules = getattr(handler, "rules", ()) + (rule,)
        return carrying
    return decorate


def requires(*permissions):
    """Give a handler a rule of its own. The result is a new function that carries the rule. Two of these on one handler
    are two rules, and a caller must pass both."""
    return _carry(permission(*permissions))


def only(*roles):
    """A rule by role, whatever permissions the caller has."""
    return _carry(Rule("role", roles))


everyone = _carry(EVERYONE)
signed_in = _carry(SIGNED_IN)


def rules_for(route):
    """An override replaces the handler's rules, and the handler's rules replace the group's default."""
    if route.override is not None:
        return (route.override,)
    return getattr(route.handler, "rules", ()) or (route.default,)


def enforce(route, caller):
    for rule in rules_for(route):
        if not rule.allows(caller):
            if not caller.signed_in:
                raise Unauthorized()
            raise Forbidden(f"{caller.role} may not call {route.key}")


def parse(value):
    """A rule as config/access*.json writes it: "everyone", "signed-in" or a list of permissions."""
    if value == "everyone":
        return EVERYONE
    if value == "signed-in":
        return SIGNED_IN
    if isinstance(value, list) and value and all(isinstance(name, str) for name in value):
        return permission(*value)
    raise ValueError(f"not an access rule: {value!r}")


def apply_overrides(routes, overrides):
    """Put the rules of config/access*.json on the routes they name."""
    by_key = {route.key: route for route in routes}
    for key, value in overrides.items():
        rule = parse(value)
        if key not in by_key:
            log.info("no route for the access rule %s, skipped", key)
            continue
        by_key[key].override = rule
