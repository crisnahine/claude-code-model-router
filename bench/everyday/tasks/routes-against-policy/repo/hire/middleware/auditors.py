"""Auditors look at everything and change nothing."""
from hire.http import Forbidden

# What auditors may do beyond reading: sign out, and have an export made.
WRITES = ("/v1/auth/", "/v1/reports/exports")

# What stays closed to them: identity documents and API keys.
CLOSED = ("/v1/documents", "/v1/keys")


def run(request):
    caller = request.caller
    if caller.role != "auditor":
        return
    if request.path.startswith(CLOSED):
        raise Forbidden("closed to auditors")
    if request.method == "GET":
        caller.reads_all = True
    elif not request.path.startswith(WRITES):
        raise Forbidden("auditors can't change anything")
