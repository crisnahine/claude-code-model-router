# 4. Deleted notes come back

*Agreed 2026-11-30. Not built yet.*

About once a week somebody deletes the wrong note. Then Osmund looks for it in last night's backup and types it in again,
without its reminders. From now on, deleting hides a note, and it can be restored.

## Deleting

- The row stays, with all that belongs to it, and gets the time of the deletion in a new column, `notes.deleted_at`. It is
  null for all other notes.
- **To everyone who reads or writes notes, a deleted note isn't there.** Every answer, count, list, mail and file is the one
  that we would give if the row were gone, as it is today, so none has a new field either. `docs/api.md` and
  `docs/commands.md` say who reads notes.
- Its title is free. Another note of the notebook can take it.
- A notebook with nothing but deleted notes is an empty one. When it is deleted, they go with it, and that is for good.
- A reminder that comes due while its note is deleted isn't given, but it isn't lost either: see below.

## Restoring

- `POST /notes/<id>/restore` answers 200 with the note, as `GET /notes/<id>` does. On the command line it is
  `restore NOTE --as PERSON`. Who may delete a note may restore it.
- The note is as it was: text, tags, links, pin, reminders. Deleting and restoring don't touch `updated_at`, so it is also
  in its old place in the list. A reminder that came due in the meantime is given the next time `remind` runs.
- When another note has the title by now, that is a 409 and nothing changes.
- For a note that isn't deleted, or that never was there, it is a 404.
- The activity gets a line with the verb `restored`. That list stays as it is otherwise. It is also where people find the
  number of a note that they want back.

## Backups

A backup has the deleted notes too. Each note in it has `deleted_at`, and `load` brings a deleted one back as deleted. A
backup from before this change has no `deleted_at` and still has to load.

## Not now

A page with all deleted notes, and throwing them away after some time. We'll see how many there are.
