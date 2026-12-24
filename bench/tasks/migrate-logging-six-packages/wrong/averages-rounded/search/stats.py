"""Stats: doc helpers for the search package."""
from obs import log

LOG = log.get(__name__)

FRESHNESS_LEVELS = {"fresh": "debug", "stale": "error", "dropped": "info", "pending": "warning"}


def most_terms(records, n):
    """The doc_ids of the n docs with the most terms, ties broken by doc_id."""
    ranked = sorted(records, key=lambda record: (-record["terms"], record["doc_id"]))
    return [record["doc_id"] for record in ranked[:n]]


def doc_ids_by_index(records):
    """The doc_ids of each index, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["index"], []).append(record["doc_id"])
    return groups


def index_summary(records, owner):
    """How many docs belong to owner and their average score."""
    mine = [record["score"] for record in records if record["index"] == owner]
    if not mine:
        LOG.info("no_docs_for_owner", index=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.info("index_average", index=owner, count=len(mine), average=round(average, 2))
    return {"count": len(mine), "average": average}


def count_in_freshness(records, freshness):
    """How many docs are in the given freshness."""
    return sum(1 for record in records if record["freshness"] == freshness)


def keep_allowed_lang(records, allowed):
    """Keep the docs whose lang is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["lang"] in allowed:
            kept.append(record)
            continue
        reason = "lang " + record["lang"] + " not allowed"
        LOG.warning("doc_rejected", doc_id=record["doc_id"], reason=reason)
    return kept


def review_freshness(records):
    """Log each doc's freshness at the level it calls for; return how many need a look."""
    for record in records:
        LOG.log(
            FRESHNESS_LEVELS[record["freshness"]],
            "doc_freshness",
            doc_id=record["doc_id"],
            freshness=record["freshness"],
        )
    return sum(1 for record in records if record["freshness"] != "fresh")
