# CI and deploy policy

Revision 2026-11, in force from 1 December 2026. It takes the place of [2025-06](policy-2025-06.md).

This policy is about two files of each service: `services/<name>/ci.json` and `services/<name>/deploy.json`.
[ci-format.md](ci-format.md) and [deploy-format.md](deploy-format.md) explain their keys. The facts on a service
that decide which rule it gets are in `catalog.json`: its language, tier, owner, whether it is public, and what data it
handles. Where a README or a file says otherwise, the catalog is right.

What the policy doesn't speak of is up to the team that owns the service. Leave it alone.

## 1. Runtime versions

| Language | Tested | Shipped |
| :-- | :-- | :-- |
| python | 3.12, 3.13, 3.14 | 3.13 |
| node | 22, 24 | 24 |
| go | 1.25, 1.26 | 1.26 |

- `matrix` in `ci.json` has all the tested versions of the service's language, and no other.
- Every `runtime` is the shipped version: the one in `deploy.json`, and the one of each job in `ci.json` that has one.

## 2. Runners

Jobs run on `ubuntu-24.04` or `ubuntu-24.04-large`. A job on an older image moves to 24.04 and keeps its size.

## 3. Time limits

Each job has a `timeout_minutes`, and this is the most that it may be:

| Job | Minutes |
| :-- | --: |
| `lint` | 5 |
| `secrets-scan`, `data-scan` | 10 |
| `unit`, `contract`, `card-scan` | 15 |
| `build` | 20 |
| `integration` | 30 |
| `e2e` | 45 |
| Any other job | 20 |

A job with a lower limit keeps it. A job with a higher one, or with none, gets the most that it may be.

`rollout.timeout_minutes` in `deploy.json` works the same way. The most is 20 for tier 1, 30 for tier 2 and 45 for
tier 3.

## 4. Required checks

`required_checks` in `ci.json` lists the jobs that must pass before a change is merged. It has at least these:

| Check | For |
| :-- | :-- |
| `lint`, `unit`, `build`, `secrets-scan` | Every service |
| `integration` | Tiers 1 and 2 |
| `e2e` | Public services |
| `data-scan` | Services that handle personal data |
| `card-scan` | Services that handle card data |

- A team may require more jobs of its own. Those stay in the list.
- If a service has no job for a check that it needs, copy the one from `ci/jobs.json` as it is, under the same name. A
  job that is there already is kept, within the limits of sections 1 to 3.
- `license-scan` and `coverage` are retired, since the package proxy and the review tool do their work now. Both go from
  every service, whether they were required or not: the job, the entry in `required_checks`, and the name in the `needs`
  of other jobs.

## 5. Who may deploy

`deployers` names who may start a deployment by hand.

| Environment | Deployers |
| :-- | :-- |
| staging | `team:<owner>` |
| production | `oncall:<owner>` and `group:release-managers` |
| production, for a service that handles card data | `group:release-managers` |

These lists are complete: nobody else is in them, and a single person (`user:...`) never is.

In production, moreover:

- `approvals` is at least 2 for tier 1 and at least 1 for tier 2. Tier 3 needs none. A service that asks for more
  approvals than it has to keeps its number.
- `auto`, which deploys each merged change without anybody starting it, is `false` for tiers 1 and 2. In tier 3 it is up
  to the team.

## 6. When production may change

`window` in production is exactly this, neither wider nor narrower:

| Tier | Days | From | To |
| :-- | :-- | :-- | :-- |
| 1 | Monday to Thursday | 09:00 | 15:00 |
| 2 | Monday to Thursday | 09:00 | 17:00 |
| 3 | Monday to Friday | 08:00 | 18:00 |

## 7. The mark

`policy` in each of the two files says which revision the file follows. It is `2026-11` once the file is in line with
this one, even if nothing else in it had to change.

## 8. Exceptions

[exceptions.md](exceptions.md) is the register of exceptions. An exception changes the one rule that it names, for the one
service that it names. All other rules hold for that service as for any other.

An exception holds up to and including its last day. After that day, or once it is withdrawn, the rule holds again.
