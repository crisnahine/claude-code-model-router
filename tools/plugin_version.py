"""Fails when a plugin change keeps a version the base branch has carried since its first release, or that a
v* tag holds.

Installs keep their cached copy until the version string changes. A version the branch carried only before its
first v* tag is free: nothing was released then, and only an install made from the branch itself holds a copy.
So is one that only a commit of a merged branch held: the base branch's own tip never carried it.
Run from the repository root:
python3 tools/plugin_version.py <base ref>
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

PLUGIN = "plugins/model-router"
MANIFEST = f"{PLUGIN}/.claude-plugin/plugin.json"


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace", check=True)


def _versions(span: str) -> set:
    """Every version the branch's own tip held over `span`: first parents only, each merge diffed against its first."""
    history = git("log", "-p", "-m", "--first-parent", "--full-history", "--format=", span, "--", MANIFEST).stdout
    return set(re.findall(r'^[+-]\s*"version"\s*:\s*"([^"]+)"', history, re.M))


def check(base: str) -> tuple[bool, str]:
    changed = subprocess.run(
        ["git", "diff", "--quiet", base, "HEAD", "--", PLUGIN, f":(exclude){PLUGIN}/README.md"]
    ).returncode
    if changed == 0:
        return True, "No plugin change."
    version = json.loads(git("show", f"HEAD:{MANIFEST}").stdout)["version"]  # the same commit the diff above reads
    if git("tag", "-l", f"v{version}").stdout.strip():
        return False, f"::error file={MANIFEST}::version {version} is already tagged v{version}; set a new version"
    released = git("tag", "-l", "v*", "--merged", base, "--sort=creatordate").stdout.split()
    carried = _versions(f"{released[0]}..{base}" if released else base)
    carried.add(json.loads(git("show", f"{base}:{MANIFEST}").stdout)["version"])
    if version in carried:
        return False, f"::error file={MANIFEST}::version {version} was already carried on {base}; set a version it has not carried since its first release"
    if released and version in _versions(base):
        return True, f"Version {version} was last carried before the first release, {released[0]}."
    return True, f"Version {version} is new."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="plugin_version", description=__doc__.split("\n\n")[0])
    parser.add_argument("base", help="the branch the change merges into, such as origin/main")
    base = parser.parse_args().base
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", "--end-of-options", f"{base}^{{commit}}"],
                      capture_output=True).returncode:
        parser.error(f"{base} is not a commit in this repository")
    ok, message = check(base)
    print(message)
    sys.exit(0 if ok else 1)
