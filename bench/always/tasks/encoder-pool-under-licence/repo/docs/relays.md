# Relays

A partner takes a programme of ours live. `desk.start(programme, partner)` starts the relay, `desk.stop(programme, partner)` ends it, and
`desk.onAir()` lists those that run. Nobody waits for `start`: whether a relay came to an end on its own is in `desk.failed()`.

`carry(programme, options)` in `relay.js` is one relay. It takes the programme's sound block by block, a block a second, has each
encoded in the partner's format, and sends it on. It ends when the programme does, or when its signal is aborted, and then it doesn't
fail.

If the session fails at a block, the relay takes another one and has the same block encoded again. The partner's player waits for
some seconds, so nobody hears it. When the same block fails for the third time, the relay fails with the error of the box, since then it is
the sound and not the session.
