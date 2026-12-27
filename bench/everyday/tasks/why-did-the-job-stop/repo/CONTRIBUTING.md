# Working on the jobs

- Python 3.9 and the standard library. The server has nothing else.
- A job never repairs a feed file. What the crews sent is what we keep, and a wrong line is theirs to correct.
- A job says in the log what it did and what it left undone. If you add a reason to leave something undone, add a line
  for it, and describe it in `docs/jobs.md`.
- No meter numbers in an error of the database: the log goes to the hosting company. A line that the import turns down
  is named by its line number, and the area office looks it up.
- `logs/` and `server/` are copies. Don't edit them, and don't merge a branch that has them into `main`.
- Run the tests before you push.
