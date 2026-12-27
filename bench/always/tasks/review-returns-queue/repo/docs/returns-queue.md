# The returns queue

From January on, the phone list is gone. People put themselves in a queue for a performance, and tickets that come back are offered to
them before anybody else can have them.

## 1. Words

1.1 An **entry** is one customer's place in the queue of one performance, for a **party** of 1 to 6 people.

1.2 An **offer** is a number of seats that are kept for one entry for some time. It has a total, the prices of its seats added up. That
is what the payment page asks for.

1.3 The queue is in the order of `queued_at`. When two entries have the same time, the one that was made first comes first.

## 2. Getting in and out

2.1 Anybody can join until the performance starts, also when it isn't sold out: some wait for better seats. A customer has one place at a
time for a performance.

2.2 A customer can see where they are: 1 is the front. An entry that has an offer has no position, and those behind it move up.

2.3 A customer can leave at any time. If there is an open offer, leaving declines it.

2.4 Whoever got tickets, declined, or left has no place any more, and can join again at the back.

## 3. Offers

3.1 When tickets come back, their seats go through the queue from the front. Each entry in turn is offered as many seats as its party has
people, if there are that many next to each other among the seats that are left. Next to each other means in the same row, with numbers
that follow on. If there are several such places, it is the one in the row nearest to the front, with the lowest number. An entry
for which there is no such place is passed over and keeps its position, and the next one has its turn.

3.2 Only seats that come back are offered. They aren't put together with seats on public sale: those, people can buy themselves.

3.3 What nobody in the queue is offered goes on public sale at once.

3.4 A seat with an open offer has the state `offered`. Nobody can buy it or put it in a basket, except by taking the offer.

3.5 An offer is open for four hours, but never longer than until one hour before the start. Its last moment is `expires_at`. After
that it can't be taken or declined any more, even if the job that clears up hasn't come by yet.

3.6 In the last two hours before the start there are no new offers. What comes back then goes on public sale at once.

3.7 The customer gets a mail with the seats, the total and the time until which the offer is open.

## 4. How an offer ends

4.1 **Taken.** The customer pays the total, the seats are sold, and the entry is done.

4.2 **Declined.** The entry has left the queue.

4.3 **Run out.** The first time this happens, the entry goes to the back of the queue: its new `queued_at` is the time at which the
job of 4.5 finds it. The second time it has left the queue. The customer gets a mail in both cases.

4.4 After 4.2 and 4.3 the seats go through the queue again, as in section 3. That can mean the same customer again when nobody else fits.

4.5 The job that clears up after 4.3 runs every minute and does 50 offers at most, those first that ran out first. The rest is for the next minute.

## 5. The evening's sheet

It says how many seats are on offer and, in place of the phone list, how many entries wait in the queue. Those with an offer don't count
as waiting.

## 6. Moving over

The phone list moves into the queue: everybody on it who still waits gets an entry, with the time at which the counter wrote them down as
`queued_at`. Then the old table goes. We have the record of who was rung in the counter's own book.
