# Changelog

All notable changes to this package are listed here, newest first.

## 3.12.4 (unreleased)

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 3.12.3 - 2026-09-02

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 3.12.2 - 2026-08-21

- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.

## 3.12.1 - 2026-07-22

- Error messages now say which field failed and why.
- The package no longer prints to standard output when it is used as a library.

## 3.12.0 - 2026-06-01

- Fixed a rare hang when two callers closed at once.
- Tests now run in a random order to catch hidden dependencies between them.

## 3.11.3 - 2026-05-06

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added a hook that runs after each item is processed.

## 3.11.2 - 2026-04-15

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 3.11.1 - 2026-03-09

- Cleaned up how temporary files are removed on exit.
- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 3.11.0 - 2026-02-22

- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.10.6 - 2026-01-05

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 3.10.5 - 2025-12-13

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- Added a hook that runs after each item is processed.
- Reading a file with a very long first line no longer uses a lot of memory.

## 3.10.4 - 2025-11-20

- Documented the limits of the cache and what happens when it is full.
- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 3.10.3 - 2025-10-14

- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.10.2 - 2025-09-02

- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.

## 3.10.1 - 2025-08-04

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.

## 3.10.0 - 2025-07-15

- Added a way to set the retry delay per call.
- Sped up start-up by loading rarely used parts on demand.
- Added a command line flag to print the version and exit.

## 3.9.6 - 2025-06-03

- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 3.9.5 - 2025-05-03

- Tests now run in a random order to catch hidden dependencies between them.
- Added a command line flag to print the version and exit.
- Cleaned up how temporary files are removed on exit.

## 3.9.4 - 2025-04-23

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.

## 3.9.3 - 2025-03-15

- Added a hook that runs after each item is processed.
- Reading a file with a very long first line no longer uses a lot of memory.

## 3.9.2 - 2025-02-21

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.

## 3.9.1 - 2025-01-04

- Added a way to set the retry delay per call.
- Fixed a rare hang when two callers closed at once.

## 3.9.0 - 2024-12-25

- Fixed output that came out in the wrong order on some systems.
- The package no longer prints to standard output when it is used as a library.
- Added a way to set the retry delay per call.

