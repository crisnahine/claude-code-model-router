# Cards and gates

Each member can open the gate of every boathouse of the league with a plastic card. Members of the kind `friend` have no
card, since they don't row.

## The code

The card has a code, such as `HALV-0105-Y`, in print and on its magnetic strip:

- four letters that are made from the surname, so that a found card can be brought back,
- the digits of the member's number,
- a check letter, by which a gate notices a card that was read wrongly.

`oarlist/cards.py` works it out.

## The gates

A gate has no line to the office. Each Sunday a volunteer takes the output of `gate-list` round on a stick. A gate opens
for the codes that are in its list and for no others.

The code isn't stored anywhere. `gate-list` works it out from the register each time, and so does the machine that prints
new cards. So a member's code has to come out the same for as long as the surname and the number are the same. In March
2025 we "improved" the letters, and 61 people stood in front of closed gates on Monday morning. A few of the codes look
odd. They are on the cards, so they are right.

Who gets a new surname gets a new card, and the old one stops working with the next list.
