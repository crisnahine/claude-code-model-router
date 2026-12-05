"""Throttle: message helpers for the notify package."""
import legacy_log

LOG = legacy_log.get(__name__)


def most_attempts(records, n):
    """The message_ids of the n messages with the most attempts, ties broken by message_id."""
    ranked = sorted(records, key=lambda record: (-record["attempts"], record["message_id"]))
    return [record["message_id"] for record in ranked[:n]]


def message_ids_by_recipient(records):
    """The message_ids of each recipient, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["recipient"], []).append(record["message_id"])
    return groups


def drop_failed(records):
    """Leave out the messages whose status is failed."""
    skipped = [record["message_id"] for record in records if record["status"] == "failed"]
    [LOG.emit("DEBUG", "skipping message message_id=%s" % skipped_id) for skipped_id in skipped]
    return [record for record in records if record["status"] != "failed"]


def by_size_bytes(records):
    """The messages by size_bytes, highest first, then by message_id."""
    return sorted(records, key=lambda record: (-record["size_bytes"], record["message_id"]))


def parse_attempts(values):
    """Each value read as a whole number of attempts; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.emit(legacy_log.ERROR, f"Bad attempts value raw={raw} error={exc}")
    LOG.emit(
        "DEBUG",
        "attempts parsed count=%d rejected=%d"
        % (len(parsed), len(values) - len(parsed)),
    )
    return parsed


def without_failed(records):
    """Leave out the messages whose status is failed."""
    skipped = [record["message_id"] for record in records if record["status"] == "failed"]
    [LOG.emit("TRACE", "skipping message message_id=%s" % skipped_id) for skipped_id in skipped]
    return [record for record in records if record["status"] != "failed"]
