"""Query: doc helpers for the search package."""
from obs import log

LOG = log.get(__name__)


def doc_ids_by_index(records):
    """The doc_ids of each index, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["index"], []).append(record["doc_id"])
    return groups


def rollup_by_index(records):
    """Total score and terms for each index, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["index"]):
        entry = out.setdefault(record["index"], {"score": 0, "terms": 0})
        entry["score"] += record["score"]
        entry["terms"] += record["terms"]
    return out


def doc_id_range(records):
    """The lowest and highest doc_id in records."""
    if not records:
        LOG.info("no_docs_to_scan")
        return {}
    first = min(record["doc_id"] for record in records)
    last = max(record["doc_id"] for record in records)
    LOG.info("doc_range", first=first, last=last)
    return {"first": first, "last": last}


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


def cap_docs(records, limit):
    """Return the docs whose score is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["score"] > limit:
            LOG.info("doc_over_limit", doc_id=record["doc_id"], score=record["score"], limit=limit)
            continue
        kept.append(record)
    LOG.debug("docs_kept", count=len(kept))
    return kept
