# 3. An order leaves from one warehouse

Accepted, 2021-09-14.

We used to split an order when no warehouse had everything. A split order costs us a second parcel, and in one of eleven
cases the parts arrived on different days and the customer wrote to us. Customers said that they would sooner choose
another tent than wait for half of an order.

So checkout looks for one warehouse that has every line, in the order of the settings, and refuses when there is none. The
shops can still ask for a transfer by hand and place the order the next day.

What follows from it: the choice of the warehouse has to be made on good figures. If the figures say that Halverby
has the stove and it doesn't, nobody looks at Norrask any more.
