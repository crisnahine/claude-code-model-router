# recommendations runbook

On call: team-growth. Dashboards: `recommendations / requests`, `recommendations / dependencies` and `recommendations / database`.

## Alerts

### database pool exhausted

Look for a long transaction in `pg_stat_activity`. The pool size is in `config/production.yaml`; raise it only together with the database's connection limit.

### nightly job failed

Jobs are safe to run again: each one picks up only the records still pending. Start it again from the scheduler once the cause is fixed.

### 504 rate above 1% for 10 minutes

A handler ran past its deadline. Look at which route, then at the slowest dependency that route calls. Raising a deadline needs the owning team's sign-off.

### 5xx rate above 2% for 5 minutes

Check the dependencies dashboard first. Most 5xx here come from a dependency that is down, not from this service's own code.

## Dependencies

- `catalog`: its team is in the same on-call rotation as ours on weekends.
- `orders`: calls fail fast when it is down; the dependencies dashboard shows its error rate.
- `search`: calls fail fast when it is down; the dependencies dashboard shows its error rate.
- `accounts`: has a status page; check it before paging its team.

## Deploying

Deploys go out through the pipeline. Production runs with `APP_ENV=production`, so `config/production.yaml` is laid over `service.yaml`. A settings change is a deploy like any other: open a pull request, get a review from the owning team, and watch the dashboards for 15 minutes after it goes out.

Roll back by deploying the previous build. Schema changes are made to work with the old and the new build, so a rollback never needs a migration of its own.
