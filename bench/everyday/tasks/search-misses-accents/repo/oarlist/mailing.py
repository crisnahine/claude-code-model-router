"""The addresses for the newsletter."""


def addresses(members):
    """Each address once, though families share one and people write it now with capitals, now without."""
    seen = {}
    for member in members:
        if member.email:
            seen.setdefault(member.email.casefold(), member.email)
    return [seen[key] for key in sorted(seen)]
