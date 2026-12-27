# What is not promised

These have changed before and may change again. Don't build on them. A change here needs no entry in the release notes.

- The wording of messages, and which mistake is named first when there are several.
- The order in which `names()`, `describe()` and `confshow` list the keys.
- How often a file is read, whether its text is kept in memory, and when a file is closed.
- Whether a file starts with a byte order mark or not makes no difference today. It may become an error.
- All modules below `moorings.conf` other than the package itself, and every name with an underscore in front.
- What a loader takes by accident. The one before 2.0 took a colon in place of the equals sign, and `y` and `n` for `get_bool`.
  We looked for both in the files of all terminals in March, and nobody uses them.
- How long a load takes, within reason.
