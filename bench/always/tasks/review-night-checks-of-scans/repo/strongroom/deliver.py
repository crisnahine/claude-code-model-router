"""Handing scans out to the reading room. docs/access.md says to whom."""
from pathlib import Path

from strongroom import config, db, events, files, items
from strongroom.checks import verify
from strongroom.errors import Closed, Damaged, StoreError


def deliver(conn, reference, folder, archivist=False):
    """Copy the newest scan of an item into a folder. Returns the path of the file."""
    item = items.get(conn, reference)
    if items.is_closed(item) and not archivist:
        raise Closed(f"{reference} is closed until the end of {item['closed_until']}")
    found = items.scans(conn, item)
    if not found:
        raise StoreError(f"there is no scan of {reference}")
    scan = found[0]
    source = _good_copy(conn, scan)
    if source is None:
        raise Damaged(f"no copy of scan {scan['number']} of {reference} is good")
    target = Path(folder) / f"{reference.replace('/', '-')}-{scan['number']}.tif"
    files.copy(source, target)
    events.log(conn, "delivered", scan["id"])
    return target


def _good_copy(conn, scan):
    """The path of the vault's copy or else of the mirror's, or None. A bad one in the vault is marked for the night."""
    for place in config.PLACES:
        result = verify.look(scan, place)
        if result == verify.GOOD:
            return files.path_of(scan["id"], place)
        if place == config.VAULT:
            with db.transaction(conn):
                verify.record(conn, scan, place, result)
    return None
