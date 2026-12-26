# Exceptions to the CI and deploy policy

The platform group grants these, for half a year at most. Ask in #platform-policy. An entry is never deleted, so that we
can see what we allowed and when. A section number is that of [policy.md](policy.md).

| No. | Service | Section | What holds instead | Granted | Last day |
| :-- | :-- | :-- | :-- | :-- | :-- |
| X-31 | checkout | 3 | `e2e` may take up to 90 minutes. | 2026-04-02 | 2026-09-30 |
| X-32 | booking | 3 | `e2e` may take up to 75 minutes. | 2026-06-01 | 2026-11-30 |
| X-33 | search | 6 | The production window is Monday to Friday, 07:00 to 19:00. | 2026-06-08 | 2026-12-07 |
| X-34 | partner-api | 5 | `group:partner-support` may deploy to production too. | 2026-07-01 | 2026-12-31 |
| X-35 | notices | 2 | `integration` may stay on `ubuntu-22.04`. | 2026-08-03 | 2027-01-31 |
| X-36 | timetable | 4 | `integration` isn't needed. | 2026-08-10 | 2027-01-31 |
| X-37 | reports | 3 | `build` may take up to 40 minutes. | 2026-09-01 | 2027-02-28 |
| X-38 | checkout | 3 | `e2e` may take up to 60 minutes. | 2026-10-01 | 2027-03-31 |
| X-39 | ledger | 1 | Python 3.11 is tested too, and 3.12 is the shipped version. | 2026-10-12 | 2027-03-31 |
| X-40 | depot | 5 | `group:depot-vendor` may deploy to staging too. | 2026-11-02 | 2027-04-30 |

## Notes

**X-31, X-38.** The card terminals in the test lab answer slowly. The team has split the suite since, and asked for less
time when it applied again.

**X-32.** The browser tests ran one after the other. They run side by side since November.

**X-33.** The index is built overnight, and the team wants to be able to replace a bad one before the morning rush.

**X-34.** Partner support switches a partner's sandbox on and off, which takes a deployment until the new console is there.

**X-35.** The mail server in the tests had no package for 24.04. It has one since the autumn. Withdrawn on 2026-11-20, at
the team's own request.

**X-36.** The service reads one file and calls nobody, so there is nothing to integrate with.

**X-37.** The fonts and the chart library are compiled from source on each build.

**X-39.** The bank runs its nightly job on 3.11 with our package inside, and it certifies each version that we ship. It has
certified 3.12. The next round is in the spring.

**X-40.** Holmbridge Systems maintains the gate controllers and tries its changes on our staging.
