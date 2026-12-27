# How the hub works

A box comes in on an **arrival** and leaves on a **train**. In between it stands in the yard.

## Ready

A box can't be loaded the moment its arrival is in. It's ready so many minutes after the time at which the arrival is expected:

| Box | Minutes |
| :-- | --: |
| cooled | 60 |
| dangerous | 150 |
| any other | 90 |

A box that is both cooled and dangerous needs the 150 minutes. When the arrival is in, `expected` holds the time at which it came, and the box is ready so many minutes after that.

## Closing

A train closes 45 minutes before it departs. A box makes the train when it is ready by then: being ready at the closing time itself is enough. After its closing time nothing is booked on a train any more.

## Room

A train has room for a number of units, a number of kilos and, for cooled boxes, a number of sockets. A box takes one unit for each ten feet begun, so a box of 45 feet takes five. Its `kilos` are those of the box with all that is in it. Each cooled box takes a socket.

## Dangerous goods

A dangerous box has a class, such as `3`. Some classes can't travel on the same train: `data/dangerous.json` has the pairs. Two boxes of one class can always travel together.

## Groups

Some customers want several boxes to travel together. These have the same `group`. All boxes of a group belong to one customer and go to one place. They can come in on different arrivals, but they are always booked on the same train, all of them or none.

## Customers

A customer is `express` or `standard`. A train can be `fast`: it doesn't stop on the way and costs more, so it is meant for the boxes of express customers. The desk can book any box on it.
