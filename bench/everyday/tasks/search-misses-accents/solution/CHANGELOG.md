# Changelog

## Unreleased

- Added: `squads` prints the age groups for a year, as the race office wants them.
- Fixed: `import` no longer stops at an empty line at the end of a club's file.
- Fixed: the search finds names with any accent, with ß, æ, œ, ø, ł, đ, ð, þ or ı, and in capitals.

## 1.6.0 (2026-08-31)

- Added: the members' page can show former members, with `former=1`.
- Changed: `gate-list` leaves out members of the kind `friend`, who have no card.
- Fixed: somebody who left on the last day of the year pays for the whole year.

## 1.5.1 (2026-05-04)

- Fixed: a member who joined in July pays half, not all, for the first year.

## 1.5.0 (2026-03-16)

- Added: the web service, for the members' page of the league's site.
- Changed: `find` searches in the town too.

## 1.4.0 (2025-11-23)

- Added: `mailing` prints the addresses for the newsletter, each once.
- Changed: `import` lists every problem of a file at once and takes nothing over while there is one.

## 1.3.0 (2025-06-09)

- Added: `check-card` for the clubs that still have a person at the gate.

## 1.2.1 (2025-03-17)

- Fixed: `gate-list` gives the codes that are on the cards again.

## 1.2.0 (2024-10-20)

- Changed: the register moved from the spreadsheet of the office to `data/members.csv`.
