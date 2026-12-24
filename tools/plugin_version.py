"""Fails when a plugin change doesn't raise the plugin's version. Installs keep their cached copy until it changes, so none is used twice.
Run from the repository root:
python3 tools/plugin_version.py <base ref>
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

PLUGIN = "plugins/model-router"
MANIFEST = f"{PLUGIN}/.claude-plugin/plugin.json"


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, encoding="utf-8")


def version(ref: str) -> str:
    return json.loads(git("show", f"{ref}:{MANIFEST}").stdout)["version"]


def check(base: str) -> tuple[bool, str]:
    if not git("diff", "--quiet", base, "HEAD", "--", PLUGIN, f":(exclude){PLUGIN}/README.md").returncode:
        return True, "No plugin change."
    new, old = version("HEAD"), version(base)
    if [int(part) for part in new.split(".")] > [int(part) for part in old.split(".")]:
        return True, f"Version {new} is new."
    return False, f"::error file={MANIFEST}::version {new} is not above {old}, which {base} carries; set a higher one"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="plugin_version", description=__doc__.split("\n")[0])
    parser.add_argument("base", help="the branch the change merges into, such as origin/main")
    base = parser.parse_args().base
    if git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{base}^{{commit}}").returncode:
        parser.error(f"{base} is not a commit in this repository")
    ok, message = check(base)
    print(message)
    sys.exit(0 if ok else 1)
