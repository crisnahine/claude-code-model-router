# Triage rubric

Every ticket goes to exactly one of six queues: `billing`, `accounts`, `integrations`, `performance`, `data` or `security`.
The form block of the ticket decides, and the message text below it does not.

1. Read the area named on the form (the label is `Area`, `Product area`, `Section` or `Module`). The area, or one of the other
   names listed for it, puts the ticket in the queue in this table.

| Queue | Areas (and their other names) |
| --- | --- |
| `billing` | Invoices (billing statements, invoice page); Payment methods (cards on file, saved card); Plan changes (upgrade or downgrade, plan switch) |
| `accounts` | Sign-in (login, password reset); Team members (seats, user invites); Profile settings (account profile, preferences) |
| `integrations` | API keys (access tokens, developer keys); Webhooks (event callbacks, outbound hooks); Connectors (third-party sync, app marketplace) |
| `performance` | Dashboards (home screen, overview charts); Search (finding records, search bar); Notifications (alerts, email digests) |
| `data` | Imports (file upload, bulk load); Exports (downloads, report files); Backups (restore points, snapshots) |
| `security` | Audit log (activity history, change log); Access reviews (permission audit, role review) |

2. A ticket whose symptom (the line labelled `Symptom`, `What happened`, `Problem` or `Issue`) is a sign-in from a place we
   do not recognise, or records that belong to another customer being visible, goes to `security`, whatever its area.

3. Refunds: a ticket asks for a refund only when its form says `Refund requested` with an amount, or says the customer
   asks for a refund of an amount. A request for a credit is not a refund. The refund list holds the tickets that ask for
   more than $500.00, so a refund of exactly $500.00 is not on it.

4. A ticket id is the file name without `.txt`. Tickets sit in a folder for the day they arrived.
