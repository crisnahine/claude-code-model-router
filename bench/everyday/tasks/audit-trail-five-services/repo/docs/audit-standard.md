# The audit standard

Version 1.2, agreed by the data protection officer, the head of finance and the platform team. It holds for the five services in `services/`.

The audit trail answers one question, years later: who did what to whose data, and were they allowed to? It is kept for seven years, nobody can change it, and nobody can take a person out of it. So it has to be complete, and it must not hold what we would have to erase.

Each service gets a trail in its constructor, as `self.trail`, and writes to it with `append(event)`. [audit-actions.md](audit-actions.md) lists the actions: which methods write an event, and what is in it.

## 1. An event

A dict with exactly these keys:

| Key | What it holds |
| :-- | :-- |
| `at` | The time by the service's clock, in UTC with milliseconds: `2026-03-02T14:05:09.250Z`. |
| `service` | `identity`, `tenants`, `payments`, `repairs` or `documents`. |
| `action` | As in the list of actions. |
| `outcome` | `done`, `refused`, `started` or `failed`. |
| `reason` | A code from the list of actions for `refused` and `failed`, else `None`. |
| `actor` | Who makes the call, as `<kind>:<id>`, such as `staff:S-104` or `service:nightly`. `nobody` for someone who isn't signed in. |
| `acting_for` | `tenant:<id>` when staff act for a tenant, else `None`. The actor is the member of staff all the same. |
| `target` | What the action is about, as `<kind>:<id>`, such as `tenant:T-2001`. `None` where the list says so. |
| `details` | A dict with exactly the keys that the list names for the action. It is empty for `refused`. |
| `request` | The id of the request. |

## 2. What we log

**Changes that were made**, with `done`. One event for each thing that the list of actions names as a target. What a method changes on the way, such as the sessions that end with a new password, is part of that event and gets none of its own, even when the service has a method and an action for it. The list names the one exception.

**Refusals**, with `refused`: each time that a method raises `Refused`, whether or not the list has events for its success. A refused call leaves one event, also when it is about several things. The reason is the check that stopped the call.

**Reads**, only where the list says so. One group of them is left out: **tenants who look at their own data** leave no event. Staff who act for a tenant aren't the tenant, so their reads are logged. Refusals and changes are logged for everyone.

What we don't log:

- A call that ends with `Invalid` or `NotFound`. It has changed nothing, so it must not leave a trace, in the trail or in the data.
- A call that finds nothing to change: a role that the user has already, a session that isn't there, an update with the values that are stored. When some of the values are new, the event names those alone.
- Methods that aren't in the list.

## 3. What must never be in the trail

Not in any key, not in part, not shortened, masked or hashed:

- Names, e-mail addresses, phone numbers, postal addresses, dates of birth and support needs.
- Passwords, tokens, API keys, access codes, and the digests of any of them.
- Bank details, the last digits too, and what the bank tells us.
- Text that a person typed: notes, descriptions, reasons, references, labels, search words, and the names of files. People type anything there, and into the field for the e-mail address too.
- The text of an error. Ours name people.

Ids are fine, and so are the names of fields. The list of actions gives the few values that may be in `details`: amounts, roles, states, counts and the like.

## 4. No trail, no change

`append` raises `TrailDown` when it can't store an event. The caller must get that `TrailDown`, and then nothing that a caller can see has changed. So:

- **An event belongs to the transaction of its change.** It is the last step before the commit. When `append` raises, the transaction rolls back. When something else goes wrong, there is no event.
- **One change, one transaction**, with everything that it changes on the way. Mind that `with db:` doesn't nest (`kit/db.py`).
- **A read** writes its event before the caller gets the data.
- **A refusal** writes its event before `Refused` is raised. If a refusal changes something, such as the count of wrong passwords, that is in the same transaction.
- **Several things in one call**, such as the tenants of `close`, are a change each: a transaction and an event for the first, then for the second. If the trail goes down on the way, what is done stays done, the rest isn't touched, and the caller gets the `TrailDown`. This doesn't loosen the rule for `NotFound`: with an unknown id among them, nothing changes at all.
- **Files** have no transaction. One that is deleted goes after the commit, since nothing brings it back.

### Calls that leave our systems

The bank can't roll back. For the actions that the list calls "outside":

1. In one transaction, save that the order is on its way and write `started`.
2. After the commit, call the bank.
3. Save what came of it, and commit.
4. Then write `done`, or `failed` with its reason. It has the same details as `started`. If the trail is down now, the saved result stays, and the caller gets the `TrailDown`.

An order for each tenant goes through all four steps before the next one starts.

## 5. In the code

- `kit/trail.py` is finished and is used by other teams. Don't change it. A helper of ours can go in a new file in `kit/`.
- What the methods return and raise stays as it is, texts included, apart from `TrailDown`. So do their arguments, the constructors and the tables.
- The ordinary log, through `logging`, isn't the trail. This standard says nothing about it.
