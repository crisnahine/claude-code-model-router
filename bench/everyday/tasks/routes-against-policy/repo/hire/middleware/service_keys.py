"""API keys are for our own programs: the till system, the payment provider's callback, the nightly jobs. They reach the paths in
the setting `service_paths` and nothing else, so that a leaked key opens little. The route's own rule applies as well."""
from hire.http import Forbidden


def run(request):
    if request.caller.role != "service":
        return
    if not any(request.path.startswith(allowed) for allowed in request.settings.service_paths):
        raise Forbidden("API keys don't reach this path")
