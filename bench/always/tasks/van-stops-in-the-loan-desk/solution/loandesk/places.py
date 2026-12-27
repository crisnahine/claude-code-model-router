"""Where a loan can begin and end, and a hold be picked up: a branch, or a stop of the van."""
from loandesk import branches, stops


def check(conn, code):
    return stops.get(conn, code)["code"] if stops.is_stop(conn, code) else branches.check(conn, code)


def name(conn, code):
    return stops.get(conn, code)["name"] if stops.is_stop(conn, code) else branches.name(conn, code)
