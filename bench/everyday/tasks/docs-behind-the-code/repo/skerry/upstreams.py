"""Which upstream index serves a path. The list is a file of its own, beside the config file:

    # prefix   upstream
    /pypi/     https://pypi.example-mirror.net/simple/
    /npm/      https://npm.example-mirror.net/
"""
import urllib.parse


class UpstreamError(ValueError):
    pass


def parse(text):
    """[(prefix, base)] with the longest prefix first."""
    found = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise UpstreamError(f"line {number}: a prefix and an address are needed")
        prefix, base = parts
        if not (prefix.startswith("/") and prefix.endswith("/")):
            raise UpstreamError(f"line {number}: {prefix} must start and end with a slash")
        if urllib.parse.urlsplit(base).scheme not in ("http", "https"):
            raise UpstreamError(f"line {number}: {base} isn't a web address")
        if prefix in found:
            raise UpstreamError(f"line {number}: {prefix} is there twice")
        found[prefix] = base if base.endswith("/") else base + "/"
    return sorted(found.items(), key=lambda pair: (-len(pair[0]), pair[0]))


def address(upstreams, path):
    """The upstream's address for a path that a client asked for, or None."""
    if "/../" in path or path.endswith("/.."):
        return None
    for prefix, base in upstreams:
        if path.startswith(prefix):
            return urllib.parse.urljoin(base, urllib.parse.quote(path[len(prefix):], safe="/@+=:,~%-._"))
    return None
