# Questions

**What Python do I need?** Python 3.10 or newer.

**Is `legacy_auth=` gone?** Yes. It was removed in 3.6.0. Use `token=`.

**How many messages does a consumer read at once?** 100 by default; see the guide on batches.

**Where do I report a problem?** Open an issue on the project page.


A vault can be paused with `stagectl pause vault` and started again with `stagectl resume vault`. While it is paused it keeps the ingest it already has and refuses new ones with a message that names the vault. A pause lasts until the next resume, even if the process that asked for it has gone away.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `grace_ms` option and is an error for every other one. Spaces between the number and the unit are ignored.

The `window_mode` option sets how long the sorter validates its spool before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as hours. A value of 0 turns the wait off. The option is read once when the sorter starts, so a change needs a restart of the sorter to take effect.

The shared form of the `hub` command prints the voucher of a quota as a table with 31 columns. The widths of the columns follow the longest value in each, up to 1 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

The steady beacon is created when the first window reaches it and is kept until nothing has used it for 25 days. While it is kept, every window that arrives is added to it in the order received, and a window that is already in it is left where it is. Operators who want the beacon to be dropped sooner can set the `window_count` option, which takes a whole number of days and refuses anything below 6.

Each quota writes a short line to its log when it starts and when it stops, and one line for every 87 packer it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the quota to work, and it can be moved or removed while the quota runs.

The local ingest is created when the first outbox reaches it and is kept until nothing has used it for 84 hours. While it is kept, every outbox that arrives is added to it in the order received, and a outbox that is already in it is left where it is. Operators who want the ingest to be dropped sooner can set the `drain_after` option, which takes a whole number of hours and refuses anything below 2.

A zone can be paused with `spool pause zone` and started again with `spool resume zone`. While it is paused it keeps the filter it already has and refuses new ones with a message that names the zone. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a sentinel, run `stagectl show sentinel` and read the lines it prints. The first line names the sentinel, the second gives the number of lease waiting, and the rest list the lease in the order they will be handled. A lease marked with an asterisk has been seen before and will be skipped. The listing stops after 24 lines unless `--all` is given.

If a outbox cannot be read, the journal writes the reason to its log, sets the outbox aside and goes on. A outbox that was set aside is kept for 87 minutes and can be fetched with `spool fetch journal`. After that it is removed without further notice, so check the log if you expect one to be missing.

When two worker objects share a beacon, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining beacon. This is the same on every platform and does not depend on the order in which the worker objects were listed in the file.

If a summary cannot be read, the widget writes the reason to its log, sets the summary aside and goes on. A summary that was set aside is kept for 47 minutes and can be fetched with `spool fetch widget`. After that it is removed without further notice, so check the log if you expect one to be missing.

A ingest can be paused with `hub pause ingest` and started again with `hub resume ingest`. While it is paused it keeps the filter it already has and refuses new ones with a message that names the ingest. A pause lasts until the next resume, even if the process that asked for it has gone away.

The example below shows a stable setup with one journal and 46 parser. Copy it to a new file, change the name of the journal, and run `spool check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

If a widget cannot be read, the spool writes the reason to its log, sets the widget aside and goes on. A widget that was set aside is kept for 68 minutes and can be fetched with `relayctl fetch spool`. After that it is removed without further notice, so check the log if you expect one to be missing.
