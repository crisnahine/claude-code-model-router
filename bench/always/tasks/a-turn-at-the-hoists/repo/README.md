# Quaydesk

Saltgarth Harbour has a landing quay with a hoist, which lifts the catch out of the boats. Every crew has a tablet on board. It
keeps a connection to Quaydesk open, asks for a turn at the hoist, and shows when to go. A screen on the quay shows who is
next.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m quaydesk quay.json
python3 -m unittest discover -s tests -t .
```

| Page | What it holds |
| :-- | :-- |
| [hoists.md](docs/hoists.md) | Who gets which hoist, and when. **Agreed with the crews for January** |
| [protocol.md](docs/protocol.md) | What a tablet and the engineer send, and what they get |
| [board.md](docs/board.md) | The screen on the quay |

All of it runs in one process with one event loop. `quay.json` has the hoists that stand today.
