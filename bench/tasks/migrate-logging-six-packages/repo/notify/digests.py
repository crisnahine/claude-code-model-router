"""Digests: message helpers for the notify package."""
import legacy_log

LOG = legacy_log.get(__name__)


def find_message(records, wanted):
    """Return the message whose message_id is wanted, or None."""
    for record in records:
        if record["message_id"] == wanted:
            return record
    LOG.emit(legacy_log.WARN, "Message not found: message_id=" + wanted + " searched="
                              + str(len(records)))
    return None


def by_size_bytes(records):
    """The messages by size_bytes, highest first, then by message_id."""
    return sorted(records, key=lambda record: (-record["size_bytes"], record["message_id"]))


def message_ids_by_recipient(records):
    """The message_ids of each recipient, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["recipient"], []).append(record["message_id"])
    return groups


def count_in_status(records, status):
    """How many messages are in the given status."""
    return sum(1 for record in records if record["status"] == status)


def total_by_channel(records):
    """Sum size_bytes for each channel."""
    totals = {}
    for record in records:
        key = record["channel"]
        totals[key] = totals.get(key, 0) + record["size_bytes"]
    for key in sorted(totals):
        LOG.emit("INFO", f"channel total channel={key} total={totals[key] / 100:.2f}")
    return totals


def drop_failed(records):
    """Leave out the messages whose status is failed."""
    skipped = [record["message_id"] for record in records if record["status"] == "failed"]
    [LOG.emit("INFO", "skipping message message_id=%s" % skipped_id) for skipped_id in skipped]
    return [record for record in records if record["status"] != "failed"]
