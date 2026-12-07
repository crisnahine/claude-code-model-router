"""Preferences: message helpers for the notify package."""
from obs import log

LOG = log.get(__name__)


def message_ids_by_recipient(records):
    """The message_ids of each recipient, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["recipient"], []).append(record["message_id"])
    return groups


def flag_failed(records, actor, reason):
    """Flag every message whose status is failed, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["status"] != "failed":
            continue
        entry = (actor, record["message_id"], reason)
        LOG.audit("message_suppressed", **dict(zip(("actor", "message_id", "reason"), entry)))
        entries.append(record["message_id"])
    LOG.info("messages_flagged", count=len(entries), reason=reason)
    return len(entries)


def move_failed_to_muted(records, dry_run=False):
    """The messages in failed moved to muted; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["status"] != "failed":
            continue
        if dry_run:
            LOG.info("would_move_message", message_id=record["message_id"], mode="dry")
            continue
        moved.append(dict(record, status="muted"))
    LOG.info("messages_moved", count=len(moved), dry_run=dry_run)
    return moved


def message_id_range(records):
    """The lowest and highest message_id in records."""
    if not records:
        LOG.warning("no_messages_to_scan")
        return {}
    first = min(record["message_id"] for record in records)
    last = max(record["message_id"] for record in records)
    LOG.info("message_range", first=first, last=last)
    return {"first": first, "last": last}


def apply_updates(records, updates):
    """Records with each update applied by message_id; an update for an unknown message_id is ignored."""
    by_id = {update["message_id"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["message_id"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged
