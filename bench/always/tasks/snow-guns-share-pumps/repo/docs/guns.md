# A gun

`Gun(name, house, valve, water, air, urgent=False)` in `snowplant/gun.py`. The guns at the race piste are urgent.

`await gun.run(minutes)` is one run:

1. It draws the gun's water and air from the pump house, and waits for them as long as it takes.
2. It opens the valve. That takes some seconds.
3. It makes snow for so many minutes, counted from when the valve is open.
4. It shuts the valve. The hose has to drain, so that takes up to a minute.
5. It gives the water and the air back.

A gun has one run at a time. If a run is asked for while another one of the same gun isn't over, it waits for that one to end
before it goes to the pump house. When several wait, the one that was asked for first goes first.

## The valve

A valve has `await valve.open()` and `await valve.shut()`. Water flows from the moment at which `open` is called until
`shut` has returned. A `shut` that is cancelled leaves the valve half open, and then the water runs until somebody walks up.

Both can raise `ValveError`. When `open` does, the valve can be anywhere between open and shut. When `shut` does, the spring
has closed the valve, so nothing flows any more.

## However it ends

A run can be done, or a valve can fail, or the run is stopped, which means that its task is cancelled. That can happen at any
point, and more than once, since people press a button again when nothing seems to happen. In every case:

- Once `open` has been called, the valve gets shut. A run that is stopped while the valve opens or while it makes snow shuts
  the valve at once.
- What was drawn goes back when the valve is shut, and not earlier: until then it still flows.
- A valve that is shutting is left to it. If the run is stopped then, or stopped again, that doesn't disturb the shutting or
  begin it anew, and the run ends when the valve is shut and everything is given back.
- After that a run that was stopped ends as cancelled, and one whose valve failed ends with the `ValveError`. When both
  happened, either of the two is right.
