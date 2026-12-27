# swellbook

Our satellite dish at Ardlee Point hears the weather buoys, and swellbook keeps what they measured: waves, gusts and air
pressure. The forecasters read the bulletin that it prints.

    python3 -m swellbook --store data/store bulletin 2026-11-28

It needs Python 3.9 and nothing else. The tests run with `python3 -m unittest`.

| Where | What |
| :-- | :-- |
| `docs/readings.md` | What a buoy sends, and what we make of it |
| `docs/commands.md` | The commands, and what they print |
| `docs/store.md` | The files of a store |
| `swellbook/` | The program |
| `support/` | What people wrote to us |
| `data/passes/` | What the receiver wrote for the passes from 26 to 28 November 2026 |
| `data/store/` | A copy of the station's store as it was after these passes, begun with the first of them |

Ardlee Point, Strand Head and the ship *Merle* each have a store of their own, which began in spring.
