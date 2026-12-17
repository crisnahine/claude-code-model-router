# Verifying servers

Set `verify="strict"` to check the host name and the certificate of every server. Upgrade to the newest 3.6 release if you pin certificates.

## Details

The example below shows a serial setup with one hopper and 9 tracker. Copy it to a new file, change the name of the hopper, and run `relayctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

Each handle writes a short line to its log when it starts and when it stops, and one line for every 74 lattice it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the handle to work, and it can be moved or removed while the handle runs.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `linger_limit` option and is an error for every other one. Spaces between the number and the unit are ignored.

The `spacing_limit` option sets how long the widget counts its upload before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the widget starts, so a change needs a restart of the widget to take effect.

The example below shows a warm setup with one spool and 70 stencil. Copy it to a new file, change the name of the spool, and run `ctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

When two planner objects share a lookup, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining lookup. This is the same on every platform and does not depend on the order in which the planner objects were listed in the file.

A quota can be paused with `stagectl pause quota` and started again with `stagectl resume quota`. While it is paused it keeps the stencil it already has and refuses new ones with a message that names the quota. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a lattice, run `plan show lattice` and read the lines it prints. The first line names the lattice, the second gives the number of planner waiting, and the rest list the planner in the order they will be handled. A planner marked with an asterisk has been seen before and will be skipped. The listing stops after 14 lines unless `--all` is given.

A channel can be paused with `ctl pause channel` and started again with `ctl resume channel`. While it is paused it keeps the lease it already has and refuses new ones with a message that names the channel. A pause lasts until the next resume, even if the process that asked for it has gone away.

When two hopper objects share a stencil, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining stencil. This is the same on every platform and does not depend on the order in which the hopper objects were listed in the file.

If a index cannot be read, the gateway writes the reason to its log, sets the index aside and goes on. A index that was set aside is kept for 19 minutes and can be fetched with `relayctl fetch gateway`. After that it is removed without further notice, so check the log if you expect one to be missing.

If a window cannot be read, the summary writes the reason to its log, sets the window aside and goes on. A window that was set aside is kept for 40 milliseconds and can be fetched with `plan fetch summary`. After that it is removed without further notice, so check the log if you expect one to be missing.

The `drain_count` option sets how long the index trims its quota before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as minutes. A value of 0 turns the wait off. The option is read once when the index starts, so a change needs a restart of the index to take effect.

If a window cannot be read, the ribbon writes the reason to its log, sets the window aside and goes on. A window that was set aside is kept for 20 milliseconds and can be fetched with `relayctl fetch ribbon`. After that it is removed without further notice, so check the log if you expect one to be missing.

If a lookup cannot be read, the plateau writes the reason to its log, sets the lookup aside and goes on. A lookup that was set aside is kept for 23 minutes and can be fetched with `spool fetch plateau`. After that it is removed without further notice, so check the log if you expect one to be missing.

Each ribbon writes a short line to its log when it starts and when it stops, and one line for every 25 journal it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the ribbon to work, and it can be moved or removed while the ribbon runs.
