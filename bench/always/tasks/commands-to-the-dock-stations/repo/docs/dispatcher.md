# The dispatcher

```js
const docks = createDispatcher({ link, clock, lines: 4 });
const { bike } = await docks.ask(17, { do: 'release', dock: 3 }, { signal });
await docks.close();
```

`ask(station, command, { signal })` gives a promise of the station's answer. `signal` is an `AbortSignal` and may be
left out. The dispatcher sends commands with `link.send(station, command, { signal })`, where the signal is one of its
own. For all waiting it uses `clock.after(ms, fn)`, which gives back a function that stops the timer.

## Words

- A command is **on the line** from the call of `link.send()` until the promise that it gave has settled, whatever has
  become of those who asked. If `link.send()` throws, that's the same as a promise that rejects at once.
- A command **waits** from `ask()` until it is sent for the first time.
- A command **pauses** when the station was busy and it's going to be sent again.
- A station is **taken** while a command for it is on the line or pauses.

## Rules

1. **One at a time.** Nothing is sent to a station that is taken, but the command that pauses there.
2. **Lines.** Over all stations, no more than `lines` commands are on the line at once.
3. **No idling.** Whenever a line is free, a command that may be sent is sent: the first one that waits for a station
   that isn't taken, or one whose pause is over. A station that is slow or busy never holds up the others.
4. **Turns.** The commands for a station are sent in the order in which they were asked for. When there are more
   commands that may be sent than free lines, those that were asked for first get them. A command that is sent again
   has the turn that it had.
5. **Questions are shared.** `{ do: 'state' }` changes nothing. When the last command that waits for the station is a
   `state` too, a new `state` joins it: one command is sent, in the turn of the first, and everybody who joined gets
   its answer or its error. A `state` that is on the line or pauses can't be joined any more, for its answer may be from
   before the question.
6. **Busy.** When the station answers with `BUSY`, the command pauses for 1 second and may then be sent again, but it's
   never sent more than 3 times. While it pauses it keeps its station, and no line. After the third `BUSY`, those who
   asked get that error. Any other error goes to those who asked at once, and the command isn't sent again.
7. **Time limit.** Each time a command is sent, it has 8 seconds. When it's still on the line then, those who asked get
   a `DockTimeout`, and the signal that went to `link.send()` is aborted. It isn't sent again, whatever comes back. The
   station stays taken and the line in use until the promise has settled.
8. **Giving up.** When the `signal` of an `ask()` is aborted, that `ask()` rejects with the signal's `reason` at once.
   With a signal that was aborted before, nothing is sent at all. One signal may belong to many asks, and all of them are
   given up in the same moment then. When nobody is left who wants the answer of a command:
   - one that waits is never sent,
   - one that pauses isn't sent again, and its station isn't taken any more,
   - for one on the line, the signal that went to `link.send()` is aborted. It isn't sent again, whatever comes back.
     The station stays taken and the line in use until the promise has settled.

   As long as one of those who joined still wants the answer, the command goes on as before, and in its turn.
9. **Closing.** After `close()`, nothing is sent any more. Everybody whose command waits or pauses gets a
   `DispatcherClosed`, and so does whoever asks from then on. A command on the line goes on, and those who asked get what
   comes back, also when it's `BUSY`. Rules 7 and 8 hold for it as before. The promise that `close()` gives resolves when
   nothing is on the line any more. It can be called again, and gives the same.
10. **Nothing stays behind.** Once an `ask()` has settled, the dispatcher has no listener on its `signal` any more: the
    round at night asks all stations with one signal. When nothing is on the line and nothing pauses, no timer runs. An
    error goes to those who asked and nowhere else.

`DockTimeout` and `DispatcherClosed` are in `src/errors.js`.
