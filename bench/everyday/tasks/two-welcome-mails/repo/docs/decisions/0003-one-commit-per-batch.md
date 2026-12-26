# 3. One commit for a batch

Date: 2025-02-04

Each commit waits for the disk, about 25 ms on the shop's machine. With a commit per mail, a newsletter to 9,000
customers spent four minutes on that alone, and the shop's own writes had to wait for the lock.

The worker now writes the results of a batch in one transaction, at the end of the batch.
