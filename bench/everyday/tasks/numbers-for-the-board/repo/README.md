# Board figures

Shiftwren makes rota software for cafes, shops and care homes. Four times a year the board gets a page with our key
figures. This repository has the exports that they come from, the page that defines them and what we have reported so far.

| Path | What is in it |
| :-- | :-- |
| `docs/board-figures.md` | The definitions that hold now, from the third quarter of 2026 on. |
| `docs/board-figures-2025.md` | The definitions that held before, up to the second quarter of 2026. |
| `docs/exports.md` | Every file in `exports/`, its columns and its habits. |
| `docs/closing-a-quarter.md` | Who does what, and when, after the end of a quarter. |
| `board/` | The figures as the board got them, one file a quarter. `board/notes/` has the text that went with them. |
| `exports/` | What billing, the accountant and the support desk gave us. Nobody edits these files. |
| `figures/` | Reads the exports. `h1_2026.py` worked out the figures of the first half of 2026, by the definitions of then. |
| `tests/` | `python3 -m unittest discover -s tests` |

We never correct a quarter that the board has seen. If a definition changes, the old figures stay as they are, and the
notes say so.

Python 3.9 and the standard library are all it takes.
