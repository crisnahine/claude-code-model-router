# Stockroom: three changes

The warehouse service keeps stock levels, buys from suppliers and invoices customers. `change1.diff`, `change2.diff` and
`change3.diff` are three changes to it, made one after the other. The files in this folder are the code after all three.
Times are whole milliseconds since the epoch and amounts are whole cents everywhere. Requests can arrive at the same time
on different threads; the sweeper, the late fee job and the supplier resend job run on their own.

## Change 1: reserving stock

An order reserves 1 to 20 lines of 1 to 100 units each, all or nothing. A line can take every unit that is available, which
is the units on hand less the units reserved. When fewer are available, the line becomes a backorder if the supplier has a
shipment of that sku that leaves at least 36 hours from now, and is refused if it leaves sooner or none is known. A
backorder holds no stock.

A reservation holds its units for 15 minutes and ends at the first millisecond of its end. When it ends, the sweeper puts
the units back on sale: the reserved count goes down by the reservation's quantity. The on-hand count is the units that are
physically in the building, and only a receipt or a shipment out changes it.

Cancelling an order voids its hold entries in the ledger and releases their stock. Reserving, cancelling and sweeping run
at the same time as each other and as everything else.

Whatever changes a sku's reserved or on-hand count must leave the available figure the stock listing shows right straight
away.

## Change 2: purchasing

A clerk, buyer or approver can draft a purchase order. An approver other than the one who drafted it approves it, which
sends it to the supplier. The order's id is the key the supplier dedupes on, so sending it twice places it once. When the
supplier does not answer, the order stays approved and a job sends it again.

Goods are received against a sent order, one sku at a time, never more than is still outstanding on that line. A receipt
that is refused changes nothing. The order is partial until every one of its lines has been received in full, then it is
received. A receipt adds its units to the sku's on-hand count.

## Change 3: invoicing

An invoice bills every unbilled shipped line of one customer, with sales tax on the subtotal rounded to the nearest cent
once for the whole invoice, unless the customer is tax exempt. It falls due after the customer's payment terms. One invoice
is made for a customer at a time, and asking for an invoice when nothing is unbilled gives nothing and must not stop the
next request for that customer.

Paying charges the card the invoice total once: the invoice's id is the key, so a retry after a lost reply can't charge
twice.

A customer who returns goods from a paid invoice gets the goods and the tax on them back on the card, less a restocking fee
of 15% of the value of the goods. The card is paid back once for each return, however many times the call to the processor
has to be tried.

A job that runs every hour adds the flat late fee, once, to each invoice that is unpaid after its due time.
