"""What each role may do."""
SCOPES = {"viewer": {"billing:read"}, "finance": {"billing:read", "billing:write"}}


def has(user, scope):
    return scope in SCOPES[user["role"]]
