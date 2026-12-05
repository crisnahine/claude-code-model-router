"""Indexer: doc helpers for the search package."""
from obs import log

LOG = log.get(__name__)


def adjust_score(records, rate):
    """Each record's score scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["score"] * rate + 50) // 100
        if scaled != record["score"]:
            log.get("root").debug(
                "score_scaled",
                doc_id=record["doc_id"],
                old=record["score"],
                new=scaled,
                rate=rate,
            )
        out.append(scaled)
    return out


def cap_docs(records, limit):
    """Return the docs whose terms is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["terms"] > limit:
            LOG.warning(
                "doc_over_limit",
                doc_id=record["doc_id"],
                terms=record["terms"],
                limit=limit,
            )
            continue
        kept.append(record)
    LOG.debug("docs_kept", count=len(kept))
    return kept


def scale_score(records, rate):
    """Each record's score scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["score"] * rate + 50) // 100
        if scaled != record["score"]:
            LOG.info(
                "score_scaled",
                doc_id=record["doc_id"],
                old=record["score"],
                new=scaled,
                rate=rate,
            )
        out.append(scaled)
    return out


def doc_problems(record):
    """What is wrong with one doc, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("doc_id", "")).startswith("DOC-"):
        problems.append("bad doc_id")
    if record.get("terms", 0) < 0:
        problems.append("negative terms")
    if record.get("freshness") not in ("fresh", "stale", "dropped", "pending"):
        problems.append("unknown freshness")
    return problems


def apply_updates(records, updates):
    """Records with each update applied by doc_id; an update for an unknown doc_id is ignored."""
    by_id = {update["doc_id"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["doc_id"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged
