# Checks of the stored copies

Disks lose data without a word. From release 3.2 on we read the copies regularly, compare them with their digests, and
put right what we can. `checks.run` is the last job of the night.

## 1. When

1.1. A copy in the vault is due for a check when its last one is 90 days old, and a copy on the mirror when it is 180
days old, since every byte from there goes through the line under the river. The time is counted for each copy by
itself, from its own last check. `config.CHECK_EVERY_DAYS` has the numbers.

1.2. The copies that were never checked come first, then those whose last check is the longest ago. A copy that is
marked as damaged is due every night until it is good, and waits for its turn like the others.

1.3. The job works from 22:00 to 5:00 and then stops as [operations](operations.md) says.

## 2. What comes out

2.1. A check has one of four results: `good`; `altered`, if the digest is another; `missing`, if there is no file; and
`unreadable`, if the disk gives an error.

2.2. Each check is a row in `checks`, for the copy that was read. A copy is marked as `damaged` when a check isn't good,
and as `good` when one is.

## 3. Repair

3.1. A damaged copy is replaced by the scan's other copy. For that the other copy is read and compared with the digest
right before, whatever was noted about it earlier: a copy that nobody has looked at for months is no proof of anything.
This check gets its row like any other.

3.2. The damaged file isn't deleted. It goes to the folder `quarantine` of its place, with the time in its name. If
there was no file, there is nothing to put there.

3.3. The new copy is read again. So a copy that was repaired has two rows in `checks` for one night: the bad one and the
good one.

3.4. If the other copy isn't good either, nothing is replaced. Both are marked as damaged, and an archivist has to look
for the original.

## 4. Handing out

4.1. If the copy in the vault isn't good when a scan is handed out, the reader gets the one from the mirror, if that is
good. The vault's copy is then marked as damaged and the bad result noted, and the night does the rest. Apart from that
a delivery is no check and leaves no row.

## 5. The mail

5.1. After a night in which something wasn't good, the archivists get one mail. It has a line for each such copy: which
item and which number of the scan, the place, the result, and whether it was repaired. After a night without damage
there is no mail.

## 6. The monthly report

6.1. It says how many checks were made in the month, how many of them weren't good, how many copies were repaired, and
how many copies are marked as damaged at the time of the report.

## 7. By hand

7.1. `admin check REFERENCE` checks all copies of an item's scans at once, at any hour, and repairs like the night does.
It prints what it found.
