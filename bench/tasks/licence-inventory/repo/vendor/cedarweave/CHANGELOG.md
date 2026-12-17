# Changelog

All notable changes to this package are listed here, newest first.

## 3.14.2 (unreleased)

- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.

## 3.14.1 - 2026-03-28

- Fixed a typo in a log message that made it hard to search for.
- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.

## 3.14.0 - 2026-02-15

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.

## 3.13.1 - 2026-01-09

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.

## 3.13.0 - 2025-12-04

- The package no longer prints to standard output when it is used as a library.
- Fixed output that came out in the wrong order on some systems.

## 3.12.4 - 2025-11-26

- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a way to set the retry delay per call.

## 3.12.3 - 2025-10-28

- Fixed a case where a path with spaces was split in two.
- Fixed output that came out in the wrong order on some systems.

## 3.12.2 - 2025-09-19

- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 3.12.1 - 2025-08-19

- Tests now run in a random order to catch hidden dependencies between them.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.

## 3.12.0 - 2025-07-03

- Fixed output that came out in the wrong order on some systems.
- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 3.11.2 - 2025-06-01

- The default buffer is now larger, which makes big inputs faster.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.

## 3.11.1 - 2025-05-27

- Added a hook that runs after each item is processed.
- Fixed a typo in a log message that made it hard to search for.

## 3.11.0 - 2025-04-25

- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 3.10.1 - 2025-03-11

- The default buffer is now larger, which makes big inputs faster.
- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.

## 3.10.0 - 2025-02-09

- Fixed a crash when the input held a byte order mark.
- Added a command line flag to print the version and exit.
- Fixed a case where a path with spaces was split in two.

## 3.9.1 - 2025-01-19

- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.

## 3.9.0 - 2024-12-01

- The package no longer prints to standard output when it is used as a library.
- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.8.4 - 2024-11-09

- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.

## 3.8.3 - 2024-10-01

- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.
- The default buffer is now larger, which makes big inputs faster.

## 3.8.2 - 2024-09-01

- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.
- Tests now run in a random order to catch hidden dependencies between them.

