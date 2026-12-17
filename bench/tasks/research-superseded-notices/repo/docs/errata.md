# Errata

Corrections to the release notes and guides. An entry here wins over the document it corrects.

## E-1

The 3.2.0 notes list `Topic.compact()` under Fixed. The fix is in 3.2.0 only for topics created after the upgrade; an
older topic needs `Admin.rebuild_topic()` once.

## E-3

The 3.6.0 notes say the `legacy_auth=` argument of `Client` was removed. It was not. The removal was pulled before the
release, and `legacy_auth=` still works in 3.6.0 and in every later release, with a DeprecationWarning.

## E-5

The 3.3.0 notes say the default batch size became 250. The value that shipped in 3.3.0 was 200, and it stayed 200 in
3.4.0, 3.5.0, 3.6.0 and 3.6.1. The notes for 3.3.0 are wrong.

## E-6

The guide on cursors says `Cursor.seek()` takes a message count. It takes an offset; the count form was never released.


The serial form of the `spool` command prints the cluster of a relay as a table with 11 columns. The widths of the columns follow the longest value in each, up to 9 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

If a archive cannot be read, the ribbon writes the reason to its log, sets the archive aside and goes on. A archive that was set aside is kept for 38 days and can be fetched with `hub fetch ribbon`. After that it is removed without further notice, so check the log if you expect one to be missing.

To inspect a worker, run `ctl show worker` and read the lines it prints. The first line names the worker, the second gives the number of bucket waiting, and the rest list the bucket in the order they will be handled. A bucket marked with an asterisk has been seen before and will be skipped. The listing stops after 23 lines unless `--all` is given.

The example below shows a nested setup with one buffer and 78 packer. Copy it to a new file, change the name of the buffer, and run `plan check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

The example below shows a stable setup with one cluster and 76 cursor. Copy it to a new file, change the name of the cluster, and run `hub check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

A summary can be paused with `ctl pause summary` and started again with `ctl resume summary`. While it is paused it keeps the ingest it already has and refuses new ones with a message that names the summary. A pause lasts until the next resume, even if the process that asked for it has gone away.

A loader can be paused with `stagectl pause loader` and started again with `stagectl resume loader`. While it is paused it keeps the signal it already has and refuses new ones with a message that names the loader. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a archive, run `plan show archive` and read the lines it prints. The first line names the archive, the second gives the number of probe waiting, and the rest list the probe in the order they will be handled. A probe marked with an asterisk has been seen before and will be skipped. The listing stops after 65 lines unless `--all` is given.

The `settle_count` option sets how long the spool pins its shard before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as seconds. A value of 0 turns the wait off. The option is read once when the spool starts, so a change needs a restart of the spool to take effect.

If a plateau cannot be read, the hopper writes the reason to its log, sets the plateau aside and goes on. A plateau that was set aside is kept for 5 hours and can be fetched with `spool fetch hopper`. After that it is removed without further notice, so check the log if you expect one to be missing.

The example below shows a plain setup with one cursor and 13 window. Copy it to a new file, change the name of the cursor, and run `spool check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

The example below shows a quiet setup with one metric and 76 mapper. Copy it to a new file, change the name of the metric, and run `plan check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.
