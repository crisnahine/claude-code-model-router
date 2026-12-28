"""Fails when a plugin change doesn't raise the plugin's version. Installs keep their cached copy until it changes, so none is used twice.
It reads the repository that it lies in, from any folder:
python3 tools/plugin_version.py <base ref>
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = "plugins/model-router"
MANIFEST = f"{PLUGIN}/.claude-plugin/plugin.json"


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, encoding="utf-8")


def version(ref: str) -> tuple[str, list[int]]:
    shown = git("show", f"{ref}:{MANIFEST}")
    if shown.returncode:
        raise ValueError(f"{ref} has no {MANIFEST}, so there is no version to compare")
    try:
        said = json.loads(shown.stdout)["version"]
    except (ValueError, KeyError, TypeError):
        said = None
    if not (isinstance(said, str) and re.fullmatch(r"\d+(\.\d+)*", said)):
        raise ValueError(f"{ref} has the version {said!r} in {MANIFEST}, not numbers with dots such as 1.2.3")
    return said, [int(part) for part in said.split(".")]


def check(base: str) -> tuple[bool, str]:
    if not git("diff", "--quiet", base, "HEAD", "--", PLUGIN, f":(exclude){PLUGIN}/README.md").returncode:
        return True, "No plugin change."
    (new, higher), (old, lower) = version("HEAD"), version(base)
    if higher > lower:
        return True, f"Version {new} is new."
    return False, f"::error file={MANIFEST}::version {new} is not above {old}, which {base} carries; set a higher one"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="plugin_version", description=__doc__.split("\n")[0])
    parser.add_argument("base", help="the branch the change merges into, such as origin/main")
    base = parser.parse_args().base
    if git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{base}^{{commit}}").returncode:
        parser.error(f"{base} is not a commit in this repository")
    try:
        ok, message = check(base)
    except ValueError as exc:
        ok, message = False, f"::error file={MANIFEST}::{exc}"
    print(message)
    sys.exit(0 if ok else 1)
