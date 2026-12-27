# The files of a vault

| File | What it has |
| :-- | :-- |
| `vault.json` | The format and the day on which the vault was made. |
| `chunks/3f/3f9a….raw` | One chunk of sound, named after the SHA-256 of its bytes. The folder has the first two characters. |
| `recordings/ID.json` | One recording. |
| `ledger.json` | For each chunk, how many need it. |
| `journal.log` | One line for each command that changed the vault, with its day. For people alone. |

A recording:

```json
{
 "id": "harbour-lights-0412",
 "title": "Harbour Lights, 12 April",
 "current": { "made": "2026-04-13", "chunks": [{ "name": "3f9a…", "size": 41200 }, { "name": "07c1…", "size": 9600 }] },
 "previous": null
}
```

`chunks` is the sound in its order. `previous` is the version before, or `null`. A recording holds the chunks of both: `undo`
must work for as long as the recording is there.

An entry of the ledger:

```json
"3f9a…": { "size": 41200, "holders": 2, "free_since": null }
```

`holders` is the number of recordings that hold the chunk. When the last one lets go, `free_since` is the day on which that
happened. `sweep` goes by it, and removes the entry with the chunk.

A chunk that is lost has its entry, too, for as long as a recording needs it.

The ledger could be worked out from the recordings at any time. We keep it because the big vault has 31,000 of them, and reading
them all takes a quarter of an hour over the network.

## Formats

| Format | Since | What changed |
| :-- | :-- | :-- |
| 1 | 3.0.0 | |
| 2 | 3.1.0 | A recording has a current and a previous version. |
| 3 | 3.2.0 | Chunks are in 256 folders. |
| 4 | next | The same files. The ledger is counted anew, since it was wrong in vaults of format 3. |

The first command that opens a vault of an older format brings it up to date, whichever command that is. This is done by
`strongroom/upgrades.js`, one step for each format, and it may take its time, since it happens once. A vault of a newer format
is refused.
