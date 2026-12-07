"""Bounces: message helpers for the notify package."""
import legacy_log

LOG = legacy_log.get(__name__)

STATUS_LEVELS = {"queued": "INFO", "sent": "DEBUG", "failed": "ERROR", "muted": "DEBUG"}


def count_by_status(records):
    """Count the messages in each status."""
    counts = {name: 0 for name in ("queued", "sent", "failed", "muted")}
    for record in records:
        counts[record["status"]] = counts.get(record["status"], 0) + 1
    bad = counts["failed"]
    LOG.emit(
        "WARN" if bad else "DEBUG",
        "message states counted failed=%d seen=%d"
        % (bad, len(records)),
    )
    return counts


def keep_allowed_channel(records, allowed):
    """Keep the messages whose channel is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["channel"] in allowed:
            kept.append(record)
            continue
        reason = "channel " + record["channel"] + " not allowed"
        LOG.emit("INFO", "Message rejected message_id=" + record["message_id"] + " reason=" + reason)
    return kept


def channel_shares(records):
    """Each channel's share of the size_bytes total, in whole percent rounded down."""
    total = sum(record["size_bytes"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["channel"]] = shares.get(record["channel"], 0) + record["size_bytes"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def review_status(records):
    """Log each message's status at the level it calls for; return how many need a look."""
    for record in records:
        LOG.emit(STATUS_LEVELS[record["status"]], "Message status message_id="
                                                  + record["message_id"] + " status="
                                                  + record["status"])
    return sum(1 for record in records if record["status"] != "sent")


def message_problems(record):
    """What is wrong with one message, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("message_id", "")).startswith("MSG-"):
        problems.append("bad message_id")
    if record.get("attempts", 0) < 0:
        problems.append("negative attempts")
    if record.get("status") not in ("queued", "sent", "failed", "muted"):
        problems.append("unknown status")
    return problems
