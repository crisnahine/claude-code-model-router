# Contributing

- One pull request for one subject. A change to a service needs a review by its owner, and a change to `docs/policy.md`
  one by the platform group.
- `python3 tools/validate.py` must pass. It checks the form of all files, and says nothing on whether they follow the
  policy. That is for the reviewer.
- JSON has an indent of two spaces. A key that has a line of its own keeps it, and the keys stay in the order that they
  are in. The merge queue minds none of this, but people read the difference.
- JSON has no comments. If a value needs a reason, put it in the service's README.
- A new job that more than two services want belongs in `ci/jobs.json`.
- An exception to the policy starts in #platform-policy, not in a pull request.

## A new service

1. Add it to `catalog.json`. The platform group sets the tier with you: 1 if passengers are stuck without the service, 2
   if they notice, 3 if only we do.
2. Copy the folder of a service in the same language, and change what differs.
3. Run `python3 tools/plan.py <name>` and look at whether the order makes sense.
