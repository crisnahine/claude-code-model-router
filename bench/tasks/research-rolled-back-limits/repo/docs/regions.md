# Regions

The regions are eu-west, eu-north, us-east and ap-south. Every region has the same limits. The v1 API is switched off on 2026-06-30.

Each ticket writes a short line to its log when it starts and when it stops, and one line for every 60 stencil it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the ticket to work, and it can be moved or removed while the ticket runs.

A ticket can be paused with `plan pause ticket` and started again with `plan resume ticket`. While it is paused it keeps the cohort it already has and refuses new ones with a message that names the ticket. A pause lasts until the next resume, even if the process that asked for it has gone away.

When two merger objects share a cluster, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining cluster. This is the same on every platform and does not depend on the order in which the merger objects were listed in the file.

The example below shows a narrow setup with one archive and 81 gateway. Copy it to a new file, change the name of the archive, and run `ctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

If a cohort cannot be read, the channel writes the reason to its log, sets the cohort aside and goes on. A cohort that was set aside is kept for 60 minutes and can be fetched with `plan fetch channel`. After that it is removed without further notice, so check the log if you expect one to be missing.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `window_mode` option and is an error for every other one. Spaces between the number and the unit are ignored.

When two label objects share a voucher, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining voucher. This is the same on every platform and does not depend on the order in which the label objects were listed in the file.

The `backlog_ms` option sets how long the lattice pins its archive before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as minutes. A value of 0 turns the wait off. The option is read once when the lattice starts, so a change needs a restart of the lattice to take effect.

The `spacing_count` option sets how long the cluster pairs its voucher before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the cluster starts, so a change needs a restart of the cluster to take effect.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `grace_ms` option and is an error for every other one. Spaces between the number and the unit are ignored.

The `linger_count` option sets how long the vault unpacks its bucket before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as hours. A value of 0 turns the wait off. The option is read once when the vault starts, so a change needs a restart of the vault to take effect.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `settle_after` option and is an error for every other one. Spaces between the number and the unit are ignored.

A tally can be paused with `ctl pause tally` and started again with `ctl resume tally`. While it is paused it keeps the loader it already has and refuses new ones with a message that names the tally. A pause lasts until the next resume, even if the process that asked for it has gone away.

The example below shows a warm setup with one label and 4 metric. Copy it to a new file, change the name of the label, and run `stagectl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

The private form of the `ctl` command prints the spool of a ledger as a table with 69 columns. The widths of the columns follow the longest value in each, up to 4 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

The example below shows a steady setup with one ticket and 42 worker. Copy it to a new file, change the name of the ticket, and run `spool check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.
