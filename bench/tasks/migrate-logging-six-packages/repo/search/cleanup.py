"""Cleanup: doc helpers for the search package."""
import legacy_log

LOG = legacy_log.get(__name__)


def by_score(records):
    """The docs by score, highest first, then by doc_id."""
    return sorted(records, key=lambda record: (-record["score"], record["doc_id"]))


def rollup_by_index(records):
    """Total score and terms for each index, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["index"]):
        entry = out.setdefault(record["index"], {"score": 0, "terms": 0})
        entry["score"] += record["score"]
        entry["terms"] += record["terms"]
    return out


def find_doc(records, wanted):
    """Return the doc whose doc_id is wanted, or None."""
    for record in records:
        if record["doc_id"] == wanted:
            return record
    LOG.emit("ERROR", "Doc not found: doc_id=" + wanted + " searched=" + str(len(records)))
    return None


def count_in_freshness(records, freshness):
    """How many docs are in the given freshness."""
    return sum(1 for record in records if record["freshness"] == freshness)


def total_by_lang(records):
    """Sum score for each lang."""
    totals = {}
    for record in records:
        key = record["lang"]
        totals[key] = totals.get(key, 0) + record["score"]
    for key in sorted(totals):
        LOG.emit("DEBUG", f"lang total lang={key} total={totals[key]}")
    return totals


def over_terms(records, threshold):
    """The doc_ids of the docs whose terms is over threshold."""
    over = [record for record in records if record["terms"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, "terms over threshold count=%d threshold=%d" % (len(over), threshold))
    return [record["doc_id"] for record in over]
