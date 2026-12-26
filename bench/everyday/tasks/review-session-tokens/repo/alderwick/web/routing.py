"""Which handler answers what. A handler's module registers it with `route` when it is imported."""
import re

OPEN, MEMBER, MANAGER = "open", "member", "manager"

_KINDS = {"id": r"([0-9]{1,15})", "day": r"([0-9]{4}-[0-9]{2}-[0-9]{2})", "link": r"([A-Za-z0-9_=.-]+)"}
_routes = []


def route(method, pattern, access):
    """Registers a handler for a pattern such as /rooms/{id}/day/{day}. Its parts are the handler's arguments."""
    expression = re.compile(re.sub(r"\{(\w+)\}", lambda part: _KINDS[part[1]], pattern.replace(".", r"\.")))

    def register(handler):
        _routes.append((method, pattern, expression, access, handler))
        return handler

    return register


def find(method, path):
    """(pattern, access, handler, arguments), or None. A handler that takes GET answers HEAD too."""
    wanted = "GET" if method == "HEAD" else method
    for known, pattern, expression, access, handler in _routes:
        match = expression.fullmatch(path)
        if match and known == wanted:
            return pattern, access, handler, match.groups()
    return None
