"""Templates: message helpers for the notify package."""
import legacy_log

LOG = legacy_log.get(__name__)


def channel_shares(records):
    """Each channel's share of the size_bytes total, in whole percent rounded down."""
    total = sum(record["size_bytes"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["channel"]] = shares.get(record["channel"], 0) + record["size_bytes"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def recipient_summary(records, owner):
    """How many messages belong to owner and their average size_bytes."""
    mine = [record["size_bytes"] for record in records if record["recipient"] == owner]
    if not mine:
        LOG.emit("NOTICE", "No messages for owner recipient=%s" % owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.emit(
        legacy_log.INFO,
        "recipient average recipient=%s count=%d average=%.2f"
        % (owner, len(mine), average),
    )
    return {"count": len(mine), "average": average}


def cap_messages(records, limit):
    """Return the messages whose attempts is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["attempts"] > limit:
            LOG.emit("NOTICE", "Message over limit message_id=" + record["message_id"]
                               + " attempts=" + str(record["attempts"]) + " limit=" + str(limit))
            continue
        kept.append(record)
    LOG.emit("TRACE", "messages kept count=%d" % (len(kept),))
    return kept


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


def count_in_status(records, status):
    """How many messages are in the given status."""
    return sum(1 for record in records if record["status"] == status)


def by_size_bytes(records):
    """The messages by size_bytes, highest first, then by message_id."""
    return sorted(records, key=lambda record: (-record["size_bytes"], record["message_id"]))


def over_attempts(records, threshold):
    """The message_ids of the messages whose attempts is over threshold."""
    over = [record for record in records if record["attempts"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, "attempts over threshold count=%d threshold=%d" % (len(over), threshold))
    return [record["message_id"] for record in over]
