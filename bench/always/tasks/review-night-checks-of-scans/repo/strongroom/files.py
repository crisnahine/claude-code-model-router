"""Where the files are, and how they are written. docs/store.md has the layout."""
import os
import shutil

from strongroom import clock, config


def path_of(scan_id, place=config.VAULT):
    """The path of a scan's copy in one of the places."""
    name = f"{scan_id:08d}"
    return config.STORE / place / name[-2:] / f"{name}.tif"


def quarantine_path_of(scan_id, place):
    """Where a damaged copy goes that is replaced now."""
    return config.STORE / place / "quarantine" / f"{scan_id:08d}-{clock.now():%Y%m%d-%H%M%S}.tif"


def in_quarantine(scan_id):
    """All that lies in quarantine of a scan, in both places."""
    return [path for place in config.PLACES for path in (config.STORE / place / "quarantine").glob(f"{scan_id:08d}-*")]


def copy(source, target):
    """Write a copy under another name and rename it when it is complete."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    with open(source, "rb") as src, open(part, "wb") as out:
        shutil.copyfileobj(src, out)
        out.flush()
        os.fsync(out.fileno())
    os.replace(part, target)


def set_aside(scan_id, place):
    """Move a damaged file into quarantine. There may be none: then it was missing."""
    target = quarantine_path_of(scan_id, place)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(path_of(scan_id, place), target)
    except FileNotFoundError:
        pass


def remove(path):
    """Delete a file. It's all right if it is gone already, since a job can run twice."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
