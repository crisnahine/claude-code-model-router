# Changelog

## 1.9.3, 2026-11-23

- `cli`: `replay` prints a refused change instead of stopping there.

## 1.9.0, 2026-10-05

- `who_may_open` is cached. The mailer asks for it before each mail, and it was half of all our reads.
- Memberships can have an end.

## 1.8.4, 2026-08-31

- `sync` tells the cache once, at the end, instead of after every unit. The dashboards had shown a spike each night.

## 1.8.2, 2026-07-13

- A group that is put into another one counts there at once. Until now that could take an hour.

## 1.8.0, 2026-06-22

- Groups can be nested. Units are nested as the HR system has them.
- `groups_of` and the groups above a group are cached one by one, so colleagues share most of the work.

## 1.7.0, 2026-03-16

- `review` and the command `why`.
- Guests.

## 1.6.0, 2025-11-19

- A change drops only what it touches. Entries carry tags. Before, each change emptied the cache.

## 1.5.0, 2025-09-08

- Folders can be closed.
