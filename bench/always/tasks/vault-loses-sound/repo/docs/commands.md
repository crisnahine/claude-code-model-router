# Commands

    node bin/strongroom.js COMMAND ... --vault FOLDER [--today DAY]

`bin/strongroom.js` only calls `main(argv, { out, err })` of `strongroom/cli.js`, which gets a function for the lines of each
stream and returns the exit code. Our tests and the cutting room's program call `main` as well.

`--today 2026-12-07` runs a command as if it were that day. Without it, it's the day of the machine's clock.

Times are in seconds from the beginning, with up to three decimals. A sound is raw: 8,000 samples a second, one byte for each,
and 128 is rest.

| Command | What it does |
| :-- | :-- |
| `init` | Makes a new vault in the folder. |
| `take ID FILE [--title TITLE]` | Takes in a sound. If the recording is there already, the sound becomes its new version. |
| `trim ID --from S --to S` | Keeps the part between the two times and drops the rest. |
| `cut ID --from S --to S` | Takes out the part between the two times. |
| `splice ID FILE --at S` | Puts another sound in at that time. |
| `undo ID` | Brings back the version before this one. Once more, and the edit is there again. |
| `copy ID NEW` | Makes a second recording with the same sound. It has one version. |
| `withdraw ID` | Takes the recording out of the vault, with both its versions. |
| `export ID FILE` | Writes the sound of the current version to a file. |
| `compare ID` | Lists the chunks that went (`-`) and came (`+`) with the last edit, in the order of the sound. A chunk that went twice is there twice. |
| `list` | One line for each recording: its length, the day of its current version, its title. |
| `usage` | One line for each recording: the bytes that it holds, and those that it holds alone, which would come free if it were withdrawn. The last line is what nobody holds and is still there. |
| `check` | Looks whether all chunks of all recordings are there. |
| `sweep` | Deletes what is due, see [sweeping.md](sweeping.md), and prints how much that was. |

`trim`, `cut`, `splice` and `take` give a recording a new version. The version before stays for `undo`, and the one before that
goes.

A command ends with 0, with 1 if it can't be done, and with 2 if the command line is wrong. For 1 and 2 it prints why, and the
vault stays as it was. `check` ends with 1 if something is missing.
