# Withdrawals

Sometimes a scan has to go: a court says so, or somebody had a right that we didn't know of. An archivist withdraws it
with `admin withdraw`.

1. From that moment on the scan is as good as gone. No part of the system hands it out, copies it, puts it back or works
   with it in any other way, but for the job in point 3.
2. The file in the vault is deleted at once. The one on the mirror stays for 30 days, in case the withdrawal was a
   mistake, and so does what lies in quarantine. Only the head of the archive can have it fetched from there, by hand.
3. After the 30 days the nightly `purge` deletes the file on the mirror and those in quarantine, and then the rows in
   `copies`. Until then the rows stay as they are. After that no file of the scan is left anywhere. The row in `scans`
   says what was withdrawn, when and why, and the events and checks stay as the record of what happened.

We have to be able to prove the third point. The event `purged` is what we show.
