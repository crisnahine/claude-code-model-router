# Runbook

**The worker.** `systemctl restart postroom-worker` on the shop's machine. A deploy does the same, with `kill -9` and no
wait. The unit starts `python3 -m postroom work` and starts it again when it ends.

**Is the worker alive?** `python3 -m postroom report` prints when each worker was last seen. The watchdog pages when that
is more than 5 minutes ago.

**A customer has no mail.** `python3 -m postroom history <address>` has what Pennant accepted. If the mail isn't there,
look at `waiting` and at `buried`. With the ID from there, `python3 -m postroom trace <id>` asks Pennant what they know
about it.

**Many mails are waiting.** Look at Pennant's status page first. When they are down, there is nothing to do: the tries go
on for almost two days. After that the mails are buried, and the shop decides what to do with them.

**The spare machine.** Copy the database file over, start the worker there with `POSTROOM_WORKER=mail-2`, and make sure
that the first one is off.

**Once a week** a cron job runs `python3 -m postroom tidy`.
