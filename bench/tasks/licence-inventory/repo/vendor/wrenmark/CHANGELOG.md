# Changelog

All notable changes to this package are listed here, newest first.

## 1.19.0 (unreleased)

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.

## 1.18.5 - 2026-02-23

- Cleaned up how temporary files are removed on exit.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.18.4 - 2026-01-05

- The package no longer prints to standard output when it is used as a library.
- Cleaned up how temporary files are removed on exit.

## 1.18.3 - 2025-12-26

- Fixed output that came out in the wrong order on some systems.
- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.

## 1.18.2 - 2025-11-05

- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.
- Cleaned up how temporary files are removed on exit.

## 1.18.1 - 2025-10-01

- Fixed a crash when the input held a byte order mark.
- Added an option to keep going after the first error.

## 1.18.0 - 2025-09-04

- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.17.3 - 2025-08-28

- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.

## 1.17.2 - 2025-07-24

- The default buffer is now larger, which makes big inputs faster.
- Fixed a rare hang when two callers closed at once.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.17.1 - 2025-06-25

- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- The package no longer prints to standard output when it is used as a library.

## 1.17.0 - 2025-05-17

- Fixed a rare hang when two callers closed at once.
- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.16.4 - 2025-04-14

- Added an option to keep going after the first error.
- Fixed a case where a path with spaces was split in two.

## 1.16.3 - 2025-03-07

- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.

## 1.16.2 - 2025-02-10

- Fixed output that came out in the wrong order on some systems.
- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.
- Added an option to keep going after the first error.

## 1.16.1 - 2025-01-09

- Error messages now say which field failed and why.
- Added a way to set the retry delay per call.
- Added an option to keep going after the first error.

## 1.16.0 - 2024-12-12

- Cleaned up how temporary files are removed on exit.
- Added a hook that runs after each item is processed.
- Fixed a crash when the input held a byte order mark.

## 1.15.6 - 2024-11-16

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 1.15.5 - 2024-10-23

- Fixed a rare hang when two callers closed at once.
- Error messages now say which field failed and why.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.15.4 - 2024-09-15

- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.

## 1.15.3 - 2024-08-08

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- Error messages now say which field failed and why.

