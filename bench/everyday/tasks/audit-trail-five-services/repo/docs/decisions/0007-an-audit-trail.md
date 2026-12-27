# 7. An audit trail that can stop us

Accepted in June.

Last winter a tenant's bank details were changed, and the rent of two months was collected from a stranger. We couldn't tell who had done it, or from where. The ordinary log had been deleted after 30 days, and it had only said that something was changed.

We looked at three ways:

- **More lines in the ordinary log.** It is deleted after 30 days and everyone in the team can read it. Both are right for a log and wrong for this.
- **Triggers in the databases.** They see every change, and can't know who made it, or that someone was refused or has only looked.
- **Events from the services**, in a file of their own that only the auditors read. We took this one.

The auditors asked for one more thing: a change that isn't in the trail must not happen. So a service stops when the trail doesn't take its event. We think that is rare enough. The runbook says what to do.

What goes in is the [standard](../audit-standard.md). The trail itself (`kit/trail.py`) is in use by the parking team since July. The services get it through their constructors since the last release, and don't write to it yet.
