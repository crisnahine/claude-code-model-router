"""Synonyms: doc helpers for the search package."""
import legacy_log

LOG = legacy_log.get(__name__)


def rollup_by_index(records):
    """Total score and terms for each index, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["index"]):
        entry = out.setdefault(record["index"], {"score": 0, "terms": 0})
        entry["score"] += record["score"]
        entry["terms"] += record["terms"]
    return out


def move_stale_to_pending(records, dry_run=False):
    """The docs in stale moved to pending; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["freshness"] != "stale":
            continue
        if dry_run:
            LOG.emit("NOTICE", "would move doc doc_id=%s mode=dry" % record["doc_id"])
            continue
        moved.append(dict(record, freshness="pending"))
    LOG.emit("INFO", f"docs moved count={len(moved)} dry_run={dry_run}")
    return moved


def flag_stale(records, actor, reason):
    """Flag every doc whose freshness is stale, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["freshness"] != "stale":
            continue
        legacy_log.audit("doc_dropped", actor, record["doc_id"], reason)
        entries.append(record["doc_id"])
    LOG.emit("NOTICE", "docs flagged count=" + str(len(entries)) + " reason=" + reason)
    return len(entries)


def count_in_freshness(records, freshness):
    """How many docs are in the given freshness."""
    return sum(1 for record in records if record["freshness"] == freshness)


def index_summary(records, owner):
    """How many docs belong to owner and their average score."""
    mine = [record["score"] for record in records if record["index"] == owner]
    if not mine:
        LOG.emit("INFO", "No docs for owner index=" + owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.emit(
        legacy_log.DEBUG,
        f"index average index={owner} count={len(mine)} average={average:.2f}",
    )
    return {"count": len(mine), "average": average}
