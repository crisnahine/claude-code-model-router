# catalog runbook

On call: team-catalog. Dashboards: `catalog / requests`, `catalog / dependencies` and `catalog / database`.

## Alerts

### 504 rate above 1% for 10 minutes

A handler ran past its deadline. Look at which route, then at the slowest dependency that route calls. Raising a deadline needs the owning team's sign-off.

### outbox lag above 2 minutes

The relay is behind. Events are kept, so nothing is lost; restart the relay if it is stuck.

### 5xx rate above 2% for 5 minutes

Check the dependencies dashboard first. Most 5xx here come from a dependency that is down, not from this service's own code.

### nightly job failed

Jobs are safe to run again: each one picks up only the records still pending. Start it again from the scheduler once the cause is fixed.

## Dependencies

- `pricing`: rate limits us per host; a burst of 429s means a job is running at the wrong time.
- `inventory`: its team is in the same on-call rotation as ours on weekends.
- `media`: its team is in the same on-call rotation as ours on weekends.
- `search`: rate limits us per host; a burst of 429s means a job is running at the wrong time.

## Deploying

Deploys go out through the pipeline. Production runs with `APP_ENV=production`, so `config/production.yaml` is laid over `service.yaml`. A settings change is a deploy like any other: open a pull request, get a review from the owning team, and watch the dashboards for 15 minutes after it goes out.

Roll back by deploying the previous build. Schema changes are made to work with the old and the new build, so a rollback never needs a migration of its own.
