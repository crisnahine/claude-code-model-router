# Layers

`load("booking", environment="staging")` puts six layers on top of one another. For each key by itself the highest layer that
sets it wins:

| | Layer | |
| :-- | :-- | :-- |
| 6 | What the caller sets: `overrides`, or `--set` on the command line | |
| 5 | Environment variables that start with `MOORINGS__` | |
| 4 | `config/local.conf` | May be missing |
| 3 | `config/services/booking.conf`, by the name of the service | May be missing |
| 2 | `config/env/staging.conf`, by the name of the environment | Must be there |
| 1 | `config/base.conf` | Must be there |

A section is never replaced as a whole. If `local.conf` sets `pool` in `[database]`, all other keys of `[database]` stay.

`+=` in a file adds to what the layers below hold ([The files](files.md#adding-to-a-list)). It is there for files only.

## Environment variables

`MOORINGS__BOOKING__ROUTES__OPEN` sets `open` in the section `booking.routes`. After the prefix, two underscores separate the
names, and capitals become small letters. A single underscore is part of a name: `MOORINGS__DATABASE__POOL_SIZE` is
`database.pool_size`.

- The value is taken as it is. There are no comments and no quotes in it, but [references](references.md) work.
- A variable that is set to the empty text counts. It sets the key to the empty text, which is how an operator switches off
  a prefix or a list that a file sets.
- A variable with the prefix that names no section and key, such as `MOORINGS__DEBUG`, is an error.
- Variables can set keys that no file has.

## What the caller sets

`overrides` maps full names to texts: `{"booking.hold": "5m"}`. These are taken as they are, like the values of environment
variables, and references work in them.
