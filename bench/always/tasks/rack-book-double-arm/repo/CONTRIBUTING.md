# Working on the rack book

- Python 3.9 and the standard library. The terminal by the gate has no network.
- `docs/rack-book.md` says what the program does. The people at the screens were told what is written there, so when the code and the page differ, the code is wrong.
- A command that is refused raises `Refused` with one sentence for the driver. Nothing else ends up on the terminal.
- Lengths are millimetres and weights are kilos, whole numbers both.

Run the tests with

```bash
python3 -m unittest discover -s tests -t .
```
