# 1. Plain files, no database

Date: 2023-02-06

The tills and the web shop both hand us files. We keep them as they come and work out each report from them.

What speaks for it:

- A wrong figure can be traced to a line in a file that nobody touched.
- A fix in the code sets every old report right, without a repair of stored figures.
- The archive of a branch is about 40 KB a day. A month is read in well under a second.

What speaks against it: each report reads its files again. So far nobody has waited for one.
