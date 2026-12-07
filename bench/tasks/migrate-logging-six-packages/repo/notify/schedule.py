"""Schedule: message helpers for the notify package."""
import legacy_log

LOG = legacy_log.get(__name__)


def by_size_bytes(records):
    """The messages by size_bytes, highest first, then by message_id."""
    return sorted(records, key=lambda record: (-record["size_bytes"], record["message_id"]))


def flag_failed(records, actor, reason):
    """Flag every message whose status is failed, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["status"] != "failed":
            continue
        legacy_log.audit("message_suppressed", actor, record["message_id"], reason)
        entries.append(record["message_id"])
    LOG.emit("INFO", "messages flagged count=%d reason=%s" % (len(entries), reason))
    return len(entries)


def plan_retries(records, attempts):
    """How many tries each message takes, reporting every retry."""
    report = lambda record, attempt: LOG.emit("NOTICE", "retrying message message_id=%s attempt=%d max_attempts=%d" % (record["message_id"], attempt, attempts))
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
            LOG.emit(
                "INFO",
                "size_bytes scaled message_id=%s old=%d new=%d rate=%d"
                % (record["message_id"], record["size_bytes"], scaled, rate),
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
