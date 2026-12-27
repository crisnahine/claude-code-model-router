"""Deletes sessions that are long over, of both kinds."""
from alderwick.auth import sessions, token_sessions


def run(conn):
    return sessions.purge(conn) + token_sessions.purge(conn)
