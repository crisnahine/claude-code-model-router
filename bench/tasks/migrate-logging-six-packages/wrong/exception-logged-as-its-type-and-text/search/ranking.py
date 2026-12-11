"""Ranking: doc helpers for the search package."""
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


def total_by_lang(records):
    """Sum score for each lang."""
    totals = {}
    for record in records:
        key = record["lang"]
        totals[key] = totals.get(key, 0) + record["score"]
    for key in sorted(totals):
        LOG.debug("lang_total", lang=key, total=totals[key] / 100)
    return totals


def count_by_freshness(records):
    """Count the docs in each freshness."""
    counts = {name: 0 for name in ("fresh", "stale", "dropped", "pending")}
    for record in records:
        counts[record["freshness"]] = counts.get(record["freshness"], 0) + 1
    bad = counts["stale"]
    LOG.log("warning" if bad else "debug", "doc_states_counted", stale=bad, seen=len(records))
    return counts


def parse_terms(values):
    """Each value read as a whole number of terms; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.warning("bad_terms_value", raw=raw, error=f"{type(exc).__name__}: {exc}")
    LOG.debug("terms_parsed", count=len(parsed), rejected=len(values) - len(parsed))
    return parsed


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
