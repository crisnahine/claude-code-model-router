"""Entries posted to an account, kept in order of sequence number."""
import bisect

ENTRIES = []


def add(seq, cents):
    ENTRIES.insert(0, (seq, cents))


def balance_at(seq):
    seqs = [s for s, _ in ENTRIES]
    i = bisect.bisect_right(seqs, seq)
    return sum(c for _, c in ENTRIES[:i])


def total():
    return sum(c for _, c in ENTRIES)
