"""Hands orders to the printing machines. Each machine watches a folder of its own in the spool."""
import json
import shutil
import time
from pathlib import Path

from common import limits
from common import settings as config
from common.queue import Queue
from common.store import Store

FINISHES = {"lustre": "lustre", "silk": "lustre", "matt": "matt", "canvas": "canvas", "aluminium": "metal"}


def machine_for(line: dict, settings) -> str:
    machine = FINISHES.get(line["finish"])
    if machine not in settings.get("press.machines"):
        raise ValueError(f"no machine here prints on {line['finish']}")
    return machine


def has_room(folder: Path, settings) -> bool:
    """A machine stops in the middle of a roll when its disk is full, so we look before we give it anything."""
    wanted = limits.photo_bytes(settings) * settings.get("press.spool_photos")
    return shutil.disk_usage(folder).free >= wanted


def hand_over(order: dict, store: Store, settings) -> list:
    """Copy the photos of an order to the machines, with a ticket for each. The ticket comes last: it starts the machine."""
    tickets = []
    for number, line in enumerate(order["lines"], 1):
        folder = Path(settings.get("store.spool")) / machine_for(line, settings)
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{order['order']}-{number:02d}"
        shutil.copyfile(store.path(line["photo"]), folder / f"{name}.bin")
        ticket = {"file": f"{name}.bin", "copies": line["copies"], "size": line["size"], "border": line.get("border", False)}
        partial = folder / f"{name}.part"
        partial.write_text(json.dumps(ticket), encoding="utf-8")
        partial.replace(folder / f"{name}.ticket")
        store.note(line["photo"], ordered=True)
        tickets.append(folder / f"{name}.ticket")
    return tickets


def main() -> None:
    settings = config.load()
    store, queue = Store(settings), Queue(settings, "press")
    spool = Path(settings.get("store.spool"))
    while True:
        taken = queue.take() if has_room(spool, settings) else None
        if taken is None:
            time.sleep(settings.get("press.pause_seconds"))
            continue
        order, confirm = taken
        hand_over(order, store, settings)
        confirm()


if __name__ == "__main__":
    main()
