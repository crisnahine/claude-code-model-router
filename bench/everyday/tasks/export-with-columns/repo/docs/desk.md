# At the desk

For volunteers, on one page. The computer is on, and the black window is the right one.

**Someone wants a thing.** Find its number on the label and the member's number on the card:

    python3 -m shedbook lend T021 M014

Seven days are usual. For a longer job add `--days 14`; 28 is the most. The program says which deposit to take. Put it in
an envelope with the number of the loan on it, and the envelope in the tin.

**A thing comes back.** Look it over first, blades and leads above all.

    python3 -m shedbook back T021

If it was late, the program says what to ask for. Use your judgement: `--waive` is there for a reason. Give the deposit
back and tear up the envelope.

**Someone asks what we have.**

    python3 -m shedbook items --category garden --free

**A thing is broken.** Put it on the red shelf, and write "broken" as its condition in `items.csv`. Then nobody can lend
it by mistake.

**At closing time.** Take the sheet in the shed down and hang up a new one:

    python3 -m shedbook report --private

Turn the old sheet into confetti, since it has names on it. The nightly job copies the books to the stick and writes the
file for the council. If the light on the stick is off in the morning, call Osric.
