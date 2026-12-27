# Operations

- **OPS-1.** One process does it all. It is set up by the environment: `GRIDHAND_PORT` (8080), `GRIDHAND_DATA` (`data`), `GRIDHAND_JOURNAL` (`journal.jsonl`) and
  `GRIDHAND_METRICS`, an address that the counters go to. Without the last one there are no metrics.
- **OPS-2.** Orders are kept in memory. When we start, the operator's system notices the new connection and sends all its orders again that aren't over.
- **OPS-3.** Metrics are for the screens in the office. Nobody waits for them, and if one gets lost, that doesn't matter.
- **OPS-4.** The journal has one line for each set point that went out, also if it is the same as the one before. Its time is that of
  the round. It is only ever added to.
- **OPS-5.** An alarm goes to standard error as one line with the word `ALARM`. The control room's system picks it up from there.
- **OPS-6.** If a round for one connection ends with an error, the others still get theirs.
