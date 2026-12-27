"""Refuses changes while the database is being moved. Set `read_only` in config/<environment>.json."""
from hire.http import Unavailable


def run(request):
    if request.settings.read_only and request.method != "GET" and not request.path.startswith("/v1/auth/"):
        raise Unavailable("changes are switched off for maintenance")
