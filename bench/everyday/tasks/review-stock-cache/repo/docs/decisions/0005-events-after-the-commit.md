# 5. Events go out after the commit

Accepted, 2022-04-02.

The reorder watcher once put a purchase on the buyers' list for a delivery whose transaction was rolled back a moment
later. Since then a write publishes after its transaction, and the service holds that to be part of its contract.

We looked at an outbox table that a second thread empties. It would survive a crash between commit and publish. Our
handlers only refresh what can be worked out again from the tables, and a crash empties the memory of the process
anyway, so we left it out.
