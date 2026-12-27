"""Whole lists for our own scripts, which get them page by page as everybody else does."""


class WalkError(Exception):
    """The pages don't add up to the list, so whatever is made from them would be wrong."""


def walk(get, name, size=50, **params):
    """Every entry of a list. `get` is Api.get or something like it that asks a server."""
    label = f"{name}?" + "&".join(f"{key}={value}" for key, value in {**params, "size": size}.items())
    entries, page = [], get(name, {**params, "size": size})
    while True:
        entries.extend(page["entries"])
        if not page["next"] or len(entries) > page["total"]:
            break
        page = get(name, {**params, "size": size, "after": page["next"]})
    seen, twice = set(), []
    for entry in entries:
        if entry["number"] in seen:
            twice.append(str(entry["number"]))
        seen.add(entry["number"])
    if len(entries) != page["total"] or twice:
        raise WalkError(f"{label}: {page['total']} entries, {len(entries)} received" + (f", {', '.join(twice)} twice" if twice else ""))
    return entries
