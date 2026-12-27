# The pump house

The pump house gives so many litres of water per second and so many cubic metres of air per minute. All guns share both.
`PumpHouse(water, air)` in `snowplant/pumphouse.py` keeps the count of what is out. The guns are tasks in one event loop, and
nobody calls it from another thread.

| Call | What it does |
| :-- | :-- |
| `await house.draw(who, water, air, urgent=False, patience=None)` | waits until the water and the air are there and returns a grant |
| `grant.give_back()` | gives both back; it doesn't wait for anything |
| `house.resize(water=None, air=None)` | a pump failed or came back: this is what the house gives from now on. `None` leaves that one as it is |
| `await house.close()` | the end of the night |
| `house.in_use` | the water and the air that are out, as `(water, air)` |
| `house.waiting` | the names of those in the line, first one first |

## The rules

**1. Never more than there is.** What is out is never more than what the house gives, neither in water nor in air. Only
`resize` can bring the house below what is out. Then those who have something keep it, and nobody gets anything until what is
out and what is asked for fit in again.

**2. Both or nothing.** Water and air are given together. Who still waits holds neither.

**3. The line.** Who can't be served waits in the line. The urgent ones stand before all others. Apart from that, who asked
first stands first. The line is served from the front, and nobody is passed over: while there isn't enough for the first
one, nobody behind it gets anything, however little that is. Who asks anew takes its place in the line like everybody else,
so it is only served straight away when nobody stands before it.

**4. At once.** What comes free belongs, from that very moment, to the first in the line, and then to as many of the next as
there is enough for. It doesn't matter why it came free, or why there is a new first one: something was given back, the house
grew, someone left the line. Whoever asks after that moment finds it taken, even if the task that was served hasn't had
its turn in the event loop yet.

**5. Patience.** Who has waited `patience` seconds gets `OutOfPatience` and is out of the line. With 0 it is now or never.
`None` waits as long as it takes.

**6. Cancelling.** A task can be cancelled as long as `draw` hasn't returned. The cancellation always goes through, and nothing
stays of the request: no place in the line and nothing that is out, even if it was served at the same moment.

**7. Too much.** Who asks for more than the whole house gives gets `TooMuch`, and doesn't join the line. When `resize`
makes the house smaller than what someone in the line asks for, that one gets `TooMuch` too.

**8. Giving back twice.** Only the first `give_back` of a grant counts.

**9. Closing.** As soon as `close` is called, all who are in the line get `Closed`, and so does everyone who asks from then on,
however much it is. A `close` returns when nothing is out any more. It can be called again, also while an earlier call is still
waiting or after one was cancelled: each call returns when nothing is out, and the house stays closed.
