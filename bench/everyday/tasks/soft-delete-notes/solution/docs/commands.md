# Commands

`python3 -m notebox --db FILE COMMAND`. With `--now 2026-11-30T08:15:00Z` before the command, it acts as if it were that
time. A command that can't do its work says why on stderr and ends with exit code 1.

| Command | What it does |
| :-- | :-- |
| `add-person NAME` | adds a person |
| `add-member NOTEBOOK NAME reader\|editor` | lets a person into a notebook, or changes their role there |
| `delete NOTE --as PERSON` | deletes a note by its number. The person has to be an editor of its notebook. |
| `digest NOTEBOOK` | prints the mail for Monday morning: how many notes there are, which are new, which changed, and links that lead nowhere |
| `export NOTEBOOK FOLDER` | writes a Markdown file for each note, and an `index.md` |
| `remind` | prints the reminders that are due, a line for each with the person, the number of the note and its title. It gives each one once. |
| `backup FILE` | writes everything to a JSON file, deleted notes too |
| `load FILE` | puts a backup into an empty database |
| `restore NOTE --as PERSON` | brings a deleted note back. The person has to be an editor of its notebook. Its number is in the activity. |
| `serve --port 8420` | answers the API on localhost |

## What cron runs

```
*/10 * * * *   python3 -m notebox --db /srv/notebox.db remind | /srv/send-reminders
0 6 * * 1      /srv/mail-digests
15 2 * * *     python3 -m notebox --db /srv/notebox.db backup /backup/notebox-$(date +\%u).json
```
