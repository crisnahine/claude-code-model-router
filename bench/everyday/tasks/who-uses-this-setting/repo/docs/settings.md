# Settings

A program gets its settings from `common/settings.py`: `load()` reads the files once, and `get("section.name")` gives a value.

## The layers

1. `config/base.json` has every setting.
2. `config/<environment>.json` lies over it, name by name. The variable `INK_ENV` says which environment it is.
3. A variable `INK__SECTION__NAME` in the environment of a program sets one setting for this program alone, and wins over both
   files.

## What a value can be

| In the file | What it means |
| :-- | :-- |
| `12`, `true`, `"text"`, a list | Itself. |
| `"${NAME}"` | The environment variable `NAME`. A program that needs the setting and hasn't got the variable stops. |
| `"${NAME:-12}"` | The same, but 12 if the program hasn't got the variable. |
| `"@section.name"` | Whatever `get("section.name")` gives in this program. |

## Where variables come from

`deploy/production.env` has the variables of production. They reach a program in one of these ways:

- **Services.** `docker compose --env-file deploy/production.env -f deploy/compose.production.yml up -d` uses the file to fill
  in each `${NAME}` that stands in the compose file. A container sees only what its own entry there gives it: the whole file if
  the entry has `env_file`, and the variables under `environment`, which win.
- **Jobs.** `jobs/run.sh` loads the file. Variables that follow the job's name in the crontab win over it.
- **Scripts.** Whoever starts one has the file loaded: the login shell of the production host does that.

## The variables of production

| Name | What it is |
| :-- | :-- |
| `INK_ENV` | The environment. |
| `PHOTO_MAX_MB` | How large a photo may be that a customer sends us, in MB. |
| `STORE_ROOT`, `QUEUE_ROOT`, `SPOOL_ROOT` | The folders of the store, the queues and the printing machines. |
| `MAILBOX_HOST`, `MAILBOX_USER` | The mailbox for photos. |
| `KEEP_DAYS` | How long we keep a photo that nobody ordered. |
| `BACKUP_TARGET` | Where the copy of the store goes. |

Passwords are not in the file. They are Docker secrets, and files below `/run/secrets` on the host.
