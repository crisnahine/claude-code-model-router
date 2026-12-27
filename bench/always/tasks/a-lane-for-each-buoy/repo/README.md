# tideway

The program of the ground station at Ferrier Point. Its dishes hear what the weather buoys send by satellite, and tideway hands
it to the weather service.

    python3 -m tideway check config.json      says whether a configuration is all right
    python3 -m tideway replay config.json FILE...     hands on what the dishes heard, from files

It needs Python 3.9 and nothing else. The tests run with `python3 -m unittest`.

| Where | What |
| :-- | :-- |
| `docs/architecture.md` | The parts, and which thread does what |
| `docs/lanes.md` | What stands between the dishes and the weather service |
| `docs/messages.md` | What a buoy sends |
| `tideway/` | The program |
| `examples/` | A configuration, and a morning at one dish |
