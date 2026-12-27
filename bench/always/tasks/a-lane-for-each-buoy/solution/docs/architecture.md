# The parts

    dish 1 ──┐
    dish 2 ──┼── Station.hear ── Lanes.put ... handle ── Station._hand_on ── Service.send
    dish 3 ──┘

- Each dish has a thread of its own (`tideway/dishes.py`). It reads lines and calls `Station.hear` for each.
- `Station.hear` reads the message and puts it into the lanes. A line that can't be read is counted and left.
- `Lanes` has the messages handled by threads of its own (`workers` in the configuration), as [lanes.md](lanes.md) describes. While
  the service is slow for one buoy, those of the others go on, and the dishes go on hearing as long as there is room.
- `Station._hand_on` sends a message to the weather service. When the message says that the buoy has lost readings, the station
  puts a request for them into the same lanes, which goes to the buoy by way of the service.
- `Service.send` is one request by HTTP. It raises `ServiceError` when the service doesn't take the message.

`replay` flushes after each file and closes the lanes at the end. In the station, `Station.stop` closes them. With
`hurry=True`, when the batteries run low, it drops what waits and writes it to `left.jsonl`.

Threads are made with `threading`. What the threads share is guarded by the part that has it, and the parts don't know each
other's locks.
