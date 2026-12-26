# What a change of a setting does

Before we change a variable in `deploy/production.env`, we list the programs that it touches, as a JSON list with one object
for each program.

## Which programs are on the list

A program is one of these:

- a service in `deploy/compose.production.yml`,
- a job in `deploy/crontab` whose line isn't commented out,
- a file in `scripts/`.

It is on the list if it works with another number after the change than before, in production as it is deployed. It doesn't
matter whether it reads the variable itself or gets the value through the settings. A program that uses the variable, a setting
or a piece of shared code, but comes to the same number as before, is not on the list. Neither is one that only notices that
another program behaves differently.

## What we write down for a change of a size

| Field | What goes in |
| :-- | :-- |
| `program` | The name of the service in the compose file, the name of the job in the crontab, or the name of the file in `scripts/`. |
| `reads` | The name under which the value gets into the program: the environment variable that its code reads, or the setting that it asks `common/settings.py` for, such as `uploads.types`. It is the first name in the program, not one that the program makes up for later. Shared code that asks for the setting on its behalf counts as the program. |
| `use` | What the program does with the size, one word of the list below. |
| `bytes` | The number that the program works with after the change, in bytes, when its own arithmetic is done: the limit it applies, the size of its parts, or the room it wants. A whole number. |

The words for `use`:

| Word | The program ... |
| :-- | :-- |
| `refuse` | turns away what is larger, and whoever sent it gets an error. |
| `skip` | leaves out what is larger and goes on with the rest. |
| `warn` | tells somebody that a thing is larger, and takes it all the same. |
| `split` | cuts what it writes into parts of this size. |
| `reserve` | looks for so much free room, and nothing goes on without it. |
