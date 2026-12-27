"""The mail with new drawings: who gets it for a folder, and how the addresses are grouped into mails."""
from typing import Dict, Iterable, List

from gatehouse.service import Gatehouse

PER_MAIL = 40  # the mail server takes at most this many recipients at once
DOMAIN = "orlestone.example"


def recipients(service: Gatehouse, folder: str, quiet: Iterable[str] = ()) -> List[str]:
    """The addresses for a folder: whoever may open it, without those who have turned the mail off."""
    off = set(quiet)
    return [f"{person}@{DOMAIN}" for person in service.who_may_open(folder) if person not in off]


def mails(service: Gatehouse, folders: Iterable[str], quiet: Iterable[str] = ()) -> List[Dict[str, object]]:
    """One mail per folder and forty recipients. A folder that nobody may open gets none."""
    found: List[Dict[str, object]] = []
    for folder in folders:
        to = recipients(service, folder, quiet)
        title = service.directory.folder(folder).title
        for start in range(0, len(to), PER_MAIL):
            found.append({"folder": folder, "subject": f"New drawings in {title}", "to": to[start:start + PER_MAIL]})
    return found
