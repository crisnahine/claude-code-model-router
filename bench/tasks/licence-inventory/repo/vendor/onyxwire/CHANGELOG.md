# Changelog

All notable changes to this package are listed here, newest first.

## 2.7.0 (unreleased)

- Error messages now say which field failed and why.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.6.6 - 2026-12-27

- Added a way to set the retry delay per call.
- Added support for a newer runtime and dropped the oldest one we supported.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.6.5 - 2026-11-24

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.6.4 - 2026-10-28

- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.
- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.

## 2.6.3 - 2026-09-09

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.

## 2.6.2 - 2026-08-13

- Fixed a crash when the input held a byte order mark.
- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 2.6.1 - 2026-07-20

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed output that came out in the wrong order on some systems.
- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.

## 2.6.0 - 2026-06-25

- Sped up start-up by loading rarely used parts on demand.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.5.2 - 2026-05-02

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added an option to keep going after the first error.

## 2.5.1 - 2026-04-16

- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.
- The package no longer prints to standard output when it is used as a library.

## 2.5.0 - 2026-03-19

- The package no longer prints to standard output when it is used as a library.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.4.5 - 2026-02-17

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- The package no longer prints to standard output when it is used as a library.

## 2.4.4 - 2026-01-28

- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.

## 2.4.3 - 2025-12-11

- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 2.4.2 - 2025-11-04

- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.4.1 - 2025-10-05

- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.
- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 2.4.0 - 2025-09-24

- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a case where a path with spaces was split in two.

## 2.3.1 - 2025-08-11

- Added a hook that runs after each item is processed.
- Fixed a typo in a log message that made it hard to search for.

## 2.3.0 - 2025-07-10

- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.

