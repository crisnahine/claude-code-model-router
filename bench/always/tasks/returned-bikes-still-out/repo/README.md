# Hirebook

The hire book of Ottermere Bikes: which bikes are in the rack, which are out and with whom, what is in the workshop, who
waits for one, and what everybody owes. It runs on the computer at the desk. The shop opens the book in the morning and
closes it in the evening.

Node 22, no packages.

    npm test
    echo 'bike E-07' | node bin/desk.js data     # one question to the copy in data/
    node bin/desk.js data                        # the desk's screen; `help` lists what it takes

| Where | What |
| :-- | :-- |
| `src/shop.js` | Opens and closes the book, and holds the rest together |
| `src/commands.js`, `src/events.js` | What the desk can do: a command makes an event, and the event changes the state |
| `src/questions.js` | What the desk can ask |
| `src/store/` | The folder on the disk |
| `docs/program.md` | How to run the book from a program |
| `docs/hires.md` | Hires, money, extras, the workshop and the waiting list |
| `docs/storage.md` | What is in the folder, and what it promises |
| `support/` | What the shop wrote to us |
| `data/` | A copy of the shop's folder, from the night of 21 June 2026 |
