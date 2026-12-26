# The cache

## Why there is one

The directory is a server at head office, on the other side of a slow line. Each read is a round trip of 40 to 70 ms,
and one question about one person can take thirty reads. The plan room asks 300 times a second.

## What it has to do

1. A question that was answered within the last hour is answered again without a single read, as long as nothing that
   its answer rests on has changed. The hour counts from the oldest read that the answer rests on. So a change that
   somebody makes on the server itself counts after an hour at the latest, whatever was asked in between.
2. Every change made through Gatehouse counts from the next question on, for all questions: `role`, `may`, `groups_of`,
   `people_in` and `who_may_open` (rule 4.2 of [the access rules](access-rules.md)). A membership with an end stops
   counting at that moment (rule 1.5), and not when an entry gets old.
3. A change costs nothing to people whom it doesn't concern. Take a person whom a change doesn't name, and who counts in
   none of the groups that it names, neither before it nor after. Take a folder whose grants the change leaves alone,
   there and further up. What `role` and `may` had answered for the two is still answered without a read. An HR export
   names the units that it changes and the people who come, go, or are suspended or reinstated.

The hour is there for changes that somebody makes on the server itself, behind our back. No change made through
Gatehouse may have to wait for it, and it isn't a means to make mistakes shorter: with 10 minutes instead of 60, the
line to head office is full by nine in the morning.

Point 3 comes from 18 November 2025. Until then, every change emptied the whole cache. That morning a project lead sorted
out her groups, 60 changes in ten minutes, and for all that time nobody in the firm could open a drawing.

## What it needn't do

- Answer quickly after a restart. The cache starts empty, and we restart at night.
- Keep more than `size` entries. When it is full, the entry that wasn't asked for the longest goes.
- Work from more than one thread. Each server process has one, and each process a cache of its own.
