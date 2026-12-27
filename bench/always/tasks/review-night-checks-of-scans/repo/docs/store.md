# The store

## Items and scans

An item is a thing on the shelves of the archive: a letter, a map, a volume. It has a reference, such as `WX/7/112`, and
a title. A scan is one file that was made of it. Scanning an item again gives a scan with the next number, and the
readers get the one with the highest number. The older ones stay.

## Copies

Each scan is kept twice: a copy in the `vault`, on the disks in the library, and one on the `mirror`, in the town hall
across the river. Both have the same path below the folder of their place: two characters of the scan's number for the
folder, then the number.

The table `copies` has one row for each copy that there should be: never two for the same scan and place. The numbers in
the monthly report, among them the space that we pay for, are counted from it. The nightly mirror job goes by the scans
of the last days and relies on this: it puts in a row for each and leaves it to the database to turn down what is there
already.

A copy is written under another name first and renamed when it is complete. So a file that is there is complete.

## Digests

When a scan is taken in we work out the digest of the file and keep it with the scan. It says whether a copy is still
what it was. Scans have SHA-256 digests since April 2016. The 41,000 before that came from the old system with MD5
digests, which we keep as they are: MD5 is good enough to notice a broken disk. `scans.algorithm` says which one a scan
has.
