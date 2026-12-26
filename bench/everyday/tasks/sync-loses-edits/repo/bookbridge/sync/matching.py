"""Which new entries of the two books are one person. Section 3 of docs/sync.md."""


def matches(desk_entries, rounds_entries):
    """[(desk entry, rounds entry)] for the entries that share an email address."""
    by_email = {}
    for entry in rounds_entries:
        for email in entry["fields"]["emails"]:
            by_email[email] = entry
    found = []
    for entry in desk_entries:
        for email in entry["fields"]["emails"]:
            if email in by_email:
                found.append((entry, by_email[email]))
                break
    return found
