"""Templates: message helpers for the notify package."""
from obs import log

LOG = log.get(__name__)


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
        LOG.info("no_messages_for_owner", recipient=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.info("recipient_average", recipient=owner, count=len(mine), average=round(average, 2))
    return {"count": len(mine), "average": average}


def cap_messages(records, limit):
    """Return the messages whose attempts is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["attempts"] > limit:
            LOG.info(
                "message_over_limit",
                message_id=record["message_id"],
                attempts=record["attempts"],
                limit=limit,
            )
            continue
        kept.append(record)
    LOG.debug("messages_kept", count=len(kept))
    return kept


def keep_allowed_channel(records, allowed):
    """Keep the messages whose channel is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["channel"] in allowed:
            kept.append(record)
            continue
        reason = "channel " + record["channel"] + " not allowed"
        LOG.info("message_rejected", message_id=record["message_id"], reason=reason)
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
    level = "error" if len(over) > 2 else "warning" if over else "debug"
    LOG.log(level, "attempts_over_threshold", count=len(over), threshold=threshold)
    return [record["message_id"] for record in over]
