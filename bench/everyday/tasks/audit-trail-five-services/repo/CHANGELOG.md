# Changes

## 2026.11

- The services take the audit trail in their constructors. They don't write to it yet.
- `documents`: links for up to 30 days, before it was 14.
- `tenants`: `merge` needs `tenants.edit` as well.

## 2026.09

- `payments`: staff who act for a tenant can no longer change bank details.
- `payments`: refunds above 500 pounds need a manager.
- `repairs`: the access code goes when the ticket closes.

## 2026.07

- `kit`: `trail.py`, shared with the parking team.
- `identity`: the lock after wrong passwords lasts 15 minutes, before it was an hour.
- `tenants`: phone numbers are kept without dashes and spaces.

## 2026.06

- The audit standard and its list of actions are agreed.
- `repairs`: `close_stale` for tickets that have been fixed for 30 days.

## 2026.04

- `documents`: a document can be put on hold.
- `identity`: API keys can be revoked by their owner.
