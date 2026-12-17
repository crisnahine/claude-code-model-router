# Changelog

All notable changes to this package are listed here, newest first.

## 2.19.0 (unreleased)

- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.

## 2.18.8 - 2026-12-28

- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.18.7 - 2026-11-01

- Fixed a crash when the input held a byte order mark.
- Sped up start-up by loading rarely used parts on demand.

## 2.18.6 - 2026-10-21

- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.

## 2.18.5 - 2026-09-19

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.18.4 - 2026-08-12

- Added a way to set the retry delay per call.
- Fixed a case where a path with spaces was split in two.
- Added a hook that runs after each item is processed.

## 2.18.3 - 2026-07-14

- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.18.2 - 2026-06-05

- Fixed a typo in a log message that made it hard to search for.
- The package no longer prints to standard output when it is used as a library.

## 2.18.1 - 2026-05-21

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.18.0 - 2026-04-21

- Fixed a case where a path with spaces was split in two.
- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.

## 2.17.5 - 2026-03-25

- Added a command line flag to print the version and exit.
- The default buffer is now larger, which makes big inputs faster.

## 2.17.4 - 2026-02-25

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.

## 2.17.3 - 2026-01-13

- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.

## 2.17.2 - 2025-12-20

- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.17.1 - 2025-11-20

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.
- Documented the limits of the cache and what happens when it is full.

## 2.17.0 - 2025-10-27

- Added a way to set the retry delay per call.
- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.16.5 - 2025-09-01

- Added a hook that runs after each item is processed.
- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.16.4 - 2025-08-13

- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.
- Fixed output that came out in the wrong order on some systems.
- Added a command line flag to print the version and exit.

## 2.16.3 - 2025-07-19

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.

## 2.16.2 - 2025-06-02

- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.

