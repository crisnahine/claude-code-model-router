"""Shared by the made-up checks, as passcheck.py is by the real ones."""
import json, sys
from pathlib import Path

work, reply = Path(sys.argv[1]), Path(sys.argv[2])


def done(ok, why):
    print("solved" if ok else why)
    sys.exit(0 if ok else 1)


def holds(name, want):
    try:
        got = json.loads((work / name).read_text())
    except (OSError, ValueError) as exc:
        done(False, f"{name}: {exc}")
    done(got == want, f"{name} is {got!r}, expected {want!r}")
