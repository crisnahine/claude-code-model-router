# Online sales

Until now the box office sold tickets only at the door, for cash. `change.diff` adds online sales: people buy tickets with a card, get their money back when they can't go, and pass a ticket on to a friend.

## Buying

A buyer picks an event, says how many tickets they want (1 to 10 in one order), can add a promo code, and pays by card. Online sales close an hour before the event starts, the same as the listing.

The price is the ticket price times the number of tickets, less the promo discount, plus a service fee of 2.5% of what is left. Discount and fee are rounded down to the cent. A promo code can be used a set number of times in all, by anyone.

The seats are held while the payment goes through, so two buyers can't get the last seat. If the card is declined, the seats and the promo code use go back straight away. Now and then the card processor takes a payment but its answer gets lost on the way back. Then the order waits as pending for 15 minutes, and an admin job settles it: if the processor has the payment, the order is paid and the tickets are issued; if not, the order lapses and its seats and promo code use go back.

## Refunds

A buyer can get their money back for a paid order until 48 hours before the event starts. They get back what they paid, less the service fee. A refund cancels all the order's tickets, also ones that were passed on, and the seats go back on sale.

## Passing a ticket on

Whoever holds a ticket can pass it to another account. The ticket gets a new code, so the old code stops working at the door. A ticket can be passed on 3 times at most, and not once online sales have closed.

## Seeing orders

A buyer can list their orders, oldest first, a page at a time (20 to a page unless they ask for another size), and open one to see its tickets. An admin can see, for each event, how many tickets are out from online sales, the money taken and the money paid back.
