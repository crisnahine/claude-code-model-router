"""Schedule: message helpers for the notify package."""
from obs import log

LOG = log.get(__name__)


def by_size_bytes(records):
    """The messages by size_bytes, highest first, then by message_id."""
    return sorted(records, key=lambda record: (-record["size_bytes"], record["message_id"]))


def flag_failed(records, actor, reason):
    """Flag every message whose status is failed, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["status"] != "failed":
            continue
        LOG.audit("message_suppressed", actor=actor, message_id=record["message_id"], reason=reason)
        entries.append(record["message_id"])
    LOG.info("messages_flagged", count=len(entries), reason=reason)
    return len(entries)


def plan_retries(records, attempts):
    """How many tries each message takes, reporting every retry."""
    report = lambda record, attempt: LOG.info("retrying_message", message_id=record["message_id"], attempt=attempt, max_attempts=attempts)
    done = []
    for record in records:
        tries = record["attempts"] % attempts + 1
        for attempt in range(2, tries + 1):
            report(record, attempt)
        done.append([record["message_id"], tries])
    return done


def page_of_messages(records, page, size):
    """One page of message_ids, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["message_id"] for record in records[start:start + size]], "more": start + size < len(records)}


def scale_size_bytes(records, rate):
    """Each record's size_bytes scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["size_bytes"] * rate + 50) // 100
        if scaled != record["size_bytes"]:
            LOG.info(
                "size_bytes_scaled",
                message_id=record["message_id"],
                old=record["size_bytes"],
                new=scaled,
                rate=rate,
            )
        out.append(scaled)
    return out


def apply_updates(records, updates):
    """Records with each update applied by message_id; an update for an unknown message_id is ignored."""
    by_id = {update["message_id"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["message_id"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged
