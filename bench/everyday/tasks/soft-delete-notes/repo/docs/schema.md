# The schema

One SQLite file. `notebox/db.py` runs the migrations that a database hasn't had when it opens it, and `user_version` is the
number of the last one.

| Table | What it holds | Since |
| :-- | :-- | :-- |
| `people` | `name`, once each | 1 |
| `notebooks` | `name`, once each, and `created_at` | 1 |
| `members` | who is `reader` or `editor` of which notebook | 1 |
| `notes` | `title`, `body`, `author_id`, `created_at`, `updated_at`, and `pinned` (since 3). A title is there once in a notebook (index `notes_title`). | 1 |
| `note_words` | which word is in which note, for the search | 2 |
| `note_tags` | which tag is on which note | 2 |
| `note_links` | which note links to which title | 3 |
| `reminders` | who is reminded of which note at `due_at`. `sent_at` is null until then. | 4 |
| `activity` | who did what: `at`, `person`, `verb`, `note_id` and the `title` as it was | 5 |

`note_words`, `note_tags` and `note_links` are worked out from the text of a note each time it is saved. They and the
reminders go when the row of the note goes (`ON DELETE CASCADE`), and members and activity go with their notebook. The notes
of a notebook don't: SQLite refuses to delete a notebook while there are rows for it in `notes`.
