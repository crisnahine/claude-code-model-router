# Running the book from a program

```js
import { openShop } from '../src/shop.js';

const shop = openShop('data', { now: () => new Date() });
const hire = shop.lend(12, [{ bike: 'E-07', extras: ['child-seat'] }], '2026-12-05T17:00:00Z');
shop.bike('E-07').place; // 'out'
shop.close();
```

`openShop(folder, { now })` opens the book in a folder, or begins a new one in a folder that is empty. `now` gives the
time as a `Date`, and the computer's clock is used without it. Only one program has a folder open at a time.

## Commands

A command does what it says, or throws `Refused` and changes nothing. `addCustomer`, `lend` and `wait` give back the
number of what they made, the others `null`. Times are texts such as `2026-12-05T17:00:00Z`, distances whole kilometres,
and money whole cents.

| Command | What it does |
| :-- | :-- |
| `setRate(kind, day, late)` | The rate for a kind of bike from now on |
| `buyBike(id, kind, size)` | A new bike in the rack |
| `buyExtra(id, name, count)` | More of an extra |
| `addCustomer(name, phone)` | A new customer |
| `changeCustomer(number, { name, phone })` | Another name or phone, or both |
| `pay(customer, cents)` | Money that came in |
| `lend(customer, [{ bike, extras }], due)` | A hire. `due` is `null` when it has no end |
| `extend(hire, due)` | Another end for a hire |
| `swap(hire, bike, by, km, damage)` | `bike` comes back and `by` goes out in its place |
| `giveBack(hire, bike, km, damage)` | A bike comes back |
| `openJob(bike, what)` | A bike from the rack goes to the workshop |
| `finishJob(job)` | It comes back from there |
| `wait(customer, kind, size)`, `stopWaiting(wait)` | On and off the waiting list |
| `close()` | The evening. After it, the shop has to be opened again |

`damage` is a text, or `null` for a bike that is as it was.

## Questions

A question changes nothing, and its answer is plain data that JSON can hold: `rack(kind)`, `bike(id)`, `out()`,
`hire(number)`, `customer(number)`, `extras()`, `workshop()` and `waiting()`. `src/questions.js` has the keys, and other
programs of the shop read them, so they stay as they are.
