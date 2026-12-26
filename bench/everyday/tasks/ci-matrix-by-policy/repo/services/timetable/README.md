# timetable

Departures of every ferry and train, for our own pages and for the open feeds. Tier 2. Owned by web.

- The service reads one file that the planning office writes, and keeps it in memory. It calls no other service.
- `feed-check` writes the open feed for a month and checks it against the format. We require it, because the map
  companies drop a feed that is wrong and take weeks to pick it up again.
- The signing key of the feed changes each spring. The date is in the vault.

When the planning office is late, the old timetable stays. That is right: an old one is better than none.
