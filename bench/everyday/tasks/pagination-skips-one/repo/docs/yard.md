# The yard

**Job.** The work on one boat for one customer. Boats come in on the crane, and each gets a card with the number of its job. When several boats come in on one tide, Tilde writes them on paper on the quay and enters them together afterwards.

**Due.** The day on which the boat has to go back into the water. It decides who gets the crane, so the calendar of the crane is made from it. Most owners name a day at once. A few say that they'll call, and those jobs have none.

**Status.** An open job can be worked on. A waiting one needs a part, better weather or a word from the owner. A job that is done stays done: if something is wrong with it, that is a new job.

**Hours.** We count quarters. An hour in the shed is 68.40 before VAT, whoever does the work.

**Part.** Something from a shelf. The minimum is what should be there so that nobody has to wait for the van. Parts with a stock of nothing and no price are bought for one job.

**Invoice.** Written when a job is done, with the hours and the parts. An invoice is never changed. If it was wrong, it is taken back with a credit note over the same amount, and a new one is written.

**Customer.** Whoever pays. Charter firms have many boats, and some boats change hands in the middle of a job; the job then stays with the one who brought it.

## The scripts

The screen in the shed asks for the newest jobs every five minutes. The calendar of the crane is written at four in the morning, for the phone of the crane driver and the harbour office. Both read whole lists page by page with `slipway/walk.py`. If the pages don't add up, they stop and leave what is there: a calendar of yesterday is better than one in which a boat is missing.
