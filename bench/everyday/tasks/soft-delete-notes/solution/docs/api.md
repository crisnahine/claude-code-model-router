# The API

JSON in both directions. The proxy signs people in and sends their name in `X-Person`. Times are in UTC, such as
`2026-11-30T08:15:00Z`.

An error is `{"error": "what went wrong"}` with one of these:

| Status | When |
| :-- | :-- |
| 400 | something in the request is missing or wrong |
| 403 | the person is a reader of the notebook, and this takes an editor |
| 404 | there is no such thing, or the person isn't a member of its notebook |
| 409 | it doesn't go with what is there, such as a title that another note of the notebook has |

## Notebooks

| Route | Answer |
| :-- | :-- |
| `GET /notebooks` | 200, a list of the person's notebooks: `id`, `name`, `role`, `notes` (how many) and `changed_at` (when a note in it changed last, null without notes) |
| `POST /notebooks` with `name` | 201, `{"id": ...}`. The person is its editor. |
| `DELETE /notebooks/<id>` | 204. For editors. 409 as long as it has notes. |
| `GET /notebooks/<id>/notes` | 200, its notes: `id`, `title`, `starts` (the first line), `pinned`, `updated_at`. Pinned ones first, then the one that changed last. `?tag=frost` for those with a tag. |
| `POST /notebooks/<id>/notes` with `title` and `body` | 201, the note. For editors. |
| `GET /notebooks/<id>/tags` | 200, `tag` and `notes` (how many), the most used first |
| `GET /notebooks/<id>/broken-links` | 200, `id` and `title` of the note with the link, and `missing`, the title that no note has |
| `GET /notebooks/<id>/activity` | 200, the last 50 things that happened: `at`, `person`, `verb`, `note_id`, `title` |

## Notes

A note is `id`, `notebook_id`, `title`, `body`, `author`, `pinned`, `tags`, `reminders`, `created_at` and `updated_at`.
Tags are the words with a `#` in the body. `[[Another title]]` in the body is a link to the note with that title in the same
notebook.

| Route | Answer |
| :-- | :-- |
| `GET /notes/<id>` | 200, the note |
| `PUT /notes/<id>` with `title`, `body` or both | 200, the note. For editors. |
| `DELETE /notes/<id>` | 204. For editors. From then on it is as if the note weren't there, until somebody restores it. |
| `POST /notes/<id>/restore` | 200, the note as it was before it was deleted. For editors. 404 for a note that isn't deleted, 409 when another note has its title by now. |
| `PUT /notes/<id>/pin`, `DELETE /notes/<id>/pin` | 200, the note. For editors. |
| `GET /notes/<id>/links` | 200, `to`: `id` and `title` of the notes that link to it, `from`: the `title`s that it links to, each with the `id` of that note or null |
| `POST /notes/<id>/reminders` with `due_at` | 201, the note. The reminder is for the person who asks. |

## Across notebooks

| Route | Answer |
| :-- | :-- |
| `GET /search?q=frost+fleece` | 200, the notes with all these words, at most 50. `fro*` finds every word that begins so. |
| `GET /tags?start=fr` | 200, up to 10 tags that begin so |
| `GET /reminders` | 200, what the person will be reminded of: `note_id`, `title`, `due_at` |
