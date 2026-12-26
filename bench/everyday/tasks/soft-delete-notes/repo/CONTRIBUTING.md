# Changes to notebox

- Python 3.9 and the standard library. Lines of Python have at most 120 characters.
- What we decide about the design gets a short note in `docs/design/`. The code follows the note. When it turns out that it
  can't, change the note first and have somebody read it.
- **Migrations.** All four centres have databases in use, and they are at different versions. So a migration that is in the
  repository is never edited or removed. A change of the schema is a new file with the next number, and `docs/schema.md`
  says what is there afterwards.
- **Documents.** `docs/api.md` has every route and `docs/commands.md` every command. A change that adds one describes it
  there.
- **Rights.** A person who isn't a member of a notebook gets 404 for all that is in it, and a reader who tries to write gets
  403. Check this in `api.py` or `cli.py`, before anything happens.
- **Tests.** Every rule that somebody could break by accident has a test. Times are passed in as `now`, never read from the
  clock.
