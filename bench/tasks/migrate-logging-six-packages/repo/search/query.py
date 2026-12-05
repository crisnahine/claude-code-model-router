"""Query: doc helpers for the search package."""
import legacy_log

LOG = legacy_log.get(__name__)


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
        legacy_log.emit("NOTICE", "no docs to scan")
        return {}
    first = min(record["doc_id"] for record in records)
    last = max(record["doc_id"] for record in records)
    legacy_log.emit("INFO", f"doc range first={first} last={last}")
    return {"first": first, "last": last}


def flag_stale(records, actor, reason):
    """Flag every doc whose freshness is stale, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["freshness"] != "stale":
            continue
        legacy_log.audit("doc_dropped", actor, record["doc_id"], reason)
        entries.append(record["doc_id"])
    LOG.emit("NOTICE", f"docs flagged count={len(entries)} reason={reason}")
    return len(entries)


def cap_docs(records, limit):
    """Return the docs whose score is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["score"] > limit:
            LOG.emit(
                legacy_log.INFO,
                "Doc over limit doc_id=%s score=%d limit=%d"
                % (record["doc_id"], record["score"], limit),
            )
            continue
        kept.append(record)
    LOG.emit("DEBUG", "docs kept count=%d" % (len(kept),))
    return kept
