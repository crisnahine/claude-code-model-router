# Mails that came twice or not at all, November 2026

Collected by Wenna Achterberg from the support mailbox. In the first four cases the worker had been restarted, by a deploy
or with the machine. `pennant-2026-11.csv` beside this page is what Pennant's dashboard gave me: each request with a
message that reached them, with its `Idempotency-Key`, the status that they gave it, and `left` under `answer` where our
side was gone before it had the answer. All times are UTC.

**Tuesday 3 November, 10:14.** A deploy during the morning rush. The worker was back after 9 seconds. Five customers who
signed up at 10:13 had no welcome mail. On Friday the mails were still in `waiting`, as `held`, with a `due_at` that had
not come yet each time I looked. All others went out at once in those days. The five mails came in the night to the 8th,
after the machine had been off.

**Sunday 8 November, 02:39.** The machine lost its power and was back at 03:25. Eleven customers got the mail about their
waiting parcel twice, at 02:39 and at 03:25. The history has it once for each of them, with the later time. Marek Hollander
and Runa Achter got their second welcome mail in the same minute, five days after the first.

**Thursday 12 November, 16:04 to 17:48.** The release that ended each worker within a second of its start. We tried eight
times until we took it back. Three password mails and a welcome mail are in `buried` with "tries used up". Pennant has a
request for one of the four, and that customer did get the mail.

**Monday 16 November, 09:00.** The machine had been off since Saturday morning for the work on the roof. Two customers got
the mail that their order is on its way on Saturday at 08:57 and once more on Monday.

**No restart, Friday 20 November.** Pennant was slow in the afternoon. Three customers got the same mail two or three
times, some minutes apart. I put it here since it looks like the same thing to the customer.
