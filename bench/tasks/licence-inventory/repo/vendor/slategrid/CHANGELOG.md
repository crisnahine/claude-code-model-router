# Changelog

All notable changes to this package are listed here, newest first.

## 4.11.0 (unreleased)

- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

## 4.10.2 - 2026-07-25

- Fixed a case where a path with spaces was split in two.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.

## 4.10.1 - 2026-06-17

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.

## 4.10.0 - 2026-05-17

- Reading a file with a very long first line no longer uses a lot of memory.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a command line flag to print the version and exit.
- Error messages now say which field failed and why.

## 4.9.6 - 2026-04-05

- Fixed a rare hang when two callers closed at once.
- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.
- The default buffer is now larger, which makes big inputs faster.

## 4.9.5 - 2026-03-10

- Added a way to set the retry delay per call.
- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 4.9.4 - 2026-02-21

- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.
- Fixed a crash when the input held a byte order mark.

## 4.9.3 - 2026-01-18

- Fixed a rare hang when two callers closed at once.
- Added support for a newer runtime and dropped the oldest one we supported.
- Sped up start-up by loading rarely used parts on demand.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.9.2 - 2025-12-15

- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.

## 4.9.1 - 2025-11-19

- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.

## 4.9.0 - 2025-10-06

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.8.2 - 2025-09-11

- Added an option to keep going after the first error.
- Fixed a case where a path with spaces was split in two.

## 4.8.1 - 2025-08-25

- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.
- Fixed a case where a path with spaces was split in two.

## 4.8.0 - 2025-07-21

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.
- Fixed a case where a path with spaces was split in two.

## 4.7.3 - 2025-06-19

- Added a hook that runs after each item is processed.
- Fixed output that came out in the wrong order on some systems.
- Fixed a rare hang when two callers closed at once.

## 4.7.2 - 2025-05-27

- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.7.1 - 2025-04-09

- Added support for a newer runtime and dropped the oldest one we supported.
- The package no longer prints to standard output when it is used as a library.
- Fixed a crash when the input held a byte order mark.
- Error messages now say which field failed and why.

## 4.7.0 - 2025-03-25

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Error messages now say which field failed and why.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.6.0 - 2025-02-03

- Fixed a typo in a log message that made it hard to search for.
- Fixed a rare hang when two callers closed at once.

## 4.5.2 - 2025-01-27

- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.

