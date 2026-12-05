"""Crawl: doc helpers for the search package."""
from legacy_log import audit, emit, get

LOG = get(__name__)


def page_of_docs(records, page, size):
    """One page of doc_ids, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["doc_id"] for record in records[start:start + size]], "more": start + size < len(records)}


def drop_stale(records):
    """Leave out the docs whose freshness is stale."""
    skipped = [record["doc_id"] for record in records if record["freshness"] == "stale"]
    [LOG.emit("TRACE", "skipping doc doc_id=%s" % skipped_id) for skipped_id in skipped]
    return [record for record in records if record["freshness"] != "stale"]


def index_summary(records, owner):
    """How many docs belong to owner and their average score."""
    mine = [record["score"] for record in records if record["index"] == owner]
    if not mine:
        LOG.emit("INFO", "No docs for owner index=%s" % owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.emit("INFO", "index average index=%s count=%d average=%.2f" % (owner, len(mine), average))
    return {"count": len(mine), "average": average}


def lang_shares(records):
    """Each lang's share of the score total, in whole percent rounded down."""
    total = sum(record["score"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["lang"]] = shares.get(record["lang"], 0) + record["score"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def set_score(record, actor, new_value):
    """A copy of record with score set to new_value; a real change is audited."""
    old = record["score"]
    if old == new_value:
        LOG.emit("DEBUG", f"score unchanged doc_id={record['doc_id']}")
        return dict(record)
    updated = dict(record)
    updated["score"] = new_value
    audit("score_overridden", actor, record["doc_id"], old, new_value)
    LOG.emit("NOTICE", "Doc score changed doc_id=" + record["doc_id"] + " old=" + str(old) + " new="
                       + str(new_value))
    return updated
