# 1. The queue is a table in our SQLite file

Date: 2024-03-11

We looked at a message broker and at a table. A broker can't take part in the transaction that writes the customer, so
after a crash we would have customers without a mail, or mails without a customer. With the table, both are written or
neither is.

One worker is enough: on the busiest day of 2023 we sent 4,100 mails.
