"""Synonyms: doc helpers for the search package."""
from obs import log

LOG = log.get(__name__)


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
            LOG.info("would_move_doc", doc_id=record["doc_id"], mode="dry")
            continue
        moved.append(dict(record, freshness="pending"))
    LOG.info("docs_moved", count=len(moved), dry_run=dry_run)
    return moved


def flag_stale(records, actor, reason):
    """Flag every doc whose freshness is stale, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["freshness"] != "stale":
            continue
        LOG.audit("doc_dropped", actor=actor, doc_id=record["doc_id"], reason=reason)
        entries.append(record["doc_id"])
    LOG.info("docs_flagged", count=len(entries), reason=reason)
    return len(entries)


def count_in_freshness(records, freshness):
    """How many docs are in the given freshness."""
    return sum(1 for record in records if record["freshness"] == freshness)


def index_summary(records, owner):
    """How many docs belong to owner and their average score."""
    mine = [record["score"] for record in records if record["index"] == owner]
    if not mine:
        LOG.info("no_docs_for_owner", index=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.debug("index_average", index=owner, count=len(mine), average=round(average, 2))
    return {"count": len(mine), "average": average}
