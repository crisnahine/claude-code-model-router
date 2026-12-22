# Changelog

All notable changes to this package are listed here, newest first.

## 3.18.0 (unreleased)

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.17.3 - 2026-10-16

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Tests now run in a random order to catch hidden dependencies between them.

## 3.17.2 - 2026-09-03

- Added a command line flag to print the version and exit.
- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.

## 3.17.1 - 2026-08-09

- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.

## 3.17.0 - 2026-07-28

- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a case where a path with spaces was split in two.

## 3.16.1 - 2026-06-23

- Fixed output that came out in the wrong order on some systems.
- Fixed a case where a path with spaces was split in two.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.16.0 - 2026-05-26

- Documented the limits of the cache and what happens when it is full.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.15.0 - 2026-04-22

- Error messages now say which field failed and why.
- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.

## 3.14.6 - 2026-03-15

- Sped up start-up by loading rarely used parts on demand.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added an option to keep going after the first error.

## 3.14.5 - 2026-02-19

- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.14.4 - 2026-01-18

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 3.14.3 - 2025-12-09

- Fixed output that came out in the wrong order on some systems.
- Added a way to set the retry delay per call.

## 3.14.2 - 2025-11-13

- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.

## 3.14.1 - 2025-10-28

- Sped up start-up by loading rarely used parts on demand.
- Documented the limits of the cache and what happens when it is full.

## 3.14.0 - 2025-09-01

- Fixed a case where a path with spaces was split in two.
- Added a hook that runs after each item is processed.

## 3.13.3 - 2025-08-17

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.
- Added a hook that runs after each item is processed.

## 3.13.2 - 2025-07-16

- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a way to set the retry delay per call.

## 3.13.1 - 2025-06-15

- Fixed output that came out in the wrong order on some systems.
- Fixed a case where a path with spaces was split in two.
- Documented the limits of the cache and what happens when it is full.

## 3.13.0 - 2025-05-17

- Added a way to set the retry delay per call.
- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.

## 3.12.3 - 2025-04-23

- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.

## 3.12.2 - 2025-03-23

- Fixed a typo in a log message that made it hard to search for.
- Documented the limits of the cache and what happens when it is full.

