# Working on Reelroom

- Whoever is on duty on Sunday must understand a plan file without asking. Write it the way the others are written: a `line` for each studio, its jobs
  below it, in the order of the week.
- Leave alone what is right, and jobs whose name begins with `x-`. Those belong to the technicians and are no programmes.
- A comment that still says something true stays.
- `node bin/reelroom.js check recorders/*.plan` and `npm test` must pass.
- No packages. It's Node 22 and what comes with it.
