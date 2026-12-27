"""Which new entries of the two books are one person. Section 3 of docs/sync.md."""


def matches(desk_entries, rounds_entries):
    """[(desk entry, rounds entry)] for those that share an email address with each other and with no one else."""
    partners = {id(entry): [] for entry in [*desk_entries, *rounds_entries]}
    for ours in desk_entries:
        for theirs in rounds_entries:
            if set(ours["fields"]["emails"]) & set(theirs["fields"]["emails"]):
                partners[id(ours)].append(theirs)
                partners[id(theirs)].append(ours)
    return [(ours, partners[id(ours)][0]) for ours in desk_entries
            if len(partners[id(ours)]) == 1 and len(partners[id(partners[id(ours)][0])]) == 1]
