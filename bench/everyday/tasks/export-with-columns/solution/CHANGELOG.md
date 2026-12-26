# Changes

## Unreleased

### Added

- `export --columns` for some of the columns, in the order in which they are named.

### Fixed

- `stats --year` took a year before we opened and printed a page of zeros. It says so now.
- `back` names the shelf that the item belongs on, not the one that it was on before the move in October.

## 1.8.0, 2026-09-14

### Added

- `late --kind` and `members --kind` for the members of one kind, such as the groups.
- `items --free` leaves out what is broken too.

### Changed

- `report` starts its week on Monday. It was Sunday, which nobody in the shed calls the start of a week.

### Fixed

- A fee never goes above the deposit of the item.

## 1.7.0, 2026-05-30

### Added

- `export --format text`, for people who want to paste a table into a mail.
- `export --since` for the loans.

### Fixed

- JSON had empty dates as `""`. They are `null` now.
- Two volunteers who booked at the same moment could leave half a file behind. A book is now written beside the old one
  and then takes its place.

## 1.6.1, 2026-02-21

### Fixed

- `lend` gave Sunday as the day to bring an item back. The day is always one when the desk is open.

## 1.6.0, 2026-01-17

### Added

- `export` writes JSON with `--format json`.
- `--private` for `members`, `late`, `report` and `export`. Names, addresses and phone numbers are left out without it.

### Changed

- The three books have the ids of items, members and loans in their first column.
