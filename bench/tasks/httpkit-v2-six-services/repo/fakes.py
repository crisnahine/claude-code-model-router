"""A transport for tests: it answers each path from a script and records the requests it was given."""


class ScriptedTransport:
    """routes maps a path to a Reply, an exception to raise, or a list of those used in turn (the last one repeats)."""

    def __init__(self, routes):
        self.routes = {path: list(outcome) if isinstance(outcome, list) else [outcome] for path, outcome in routes.items()}
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        queue = self.routes[request.path]
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome
