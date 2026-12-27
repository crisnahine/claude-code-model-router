# Sending

A set point says how many kilowatts a park may deliver. `null` is a release: the park may deliver whatever it can.

- **SND-1.** Every set point is in the journal, on the disk, before it goes out to the park. If the journal can't be written, nothing is sent and the
  round ends with an error. We have to be able to prove what we told a park.
- **SND-2.** A controller keeps a set point for 15 minutes from the moment at which it came. Then it takes it that we are gone, and the park goes back to full
  power. There is a round every 5 minutes for every connection.
- **SND-3.** A controller that gives no answer is tried three times, one right after the other. They answer at once or not at all, so
  a pause in between wouldn't help. After the third time the park counts as silent for this round, and there is an alarm.
- **SND-4.** A silent park makes no difference to the others at its connection: they get their set points in the same round.
- **SND-5.** The parks at one connection are served one after the other and never at the same time, as they share one radio channel. Each connection
  has a channel of its own.
- **SND-6.** When no order holds for a connection any more, its parks get a release. If one of them was silent, all of them get it again in the next round.
- **SND-7.** There is never more than one round at a time for a connection. A new order waits until the round before it is through.
