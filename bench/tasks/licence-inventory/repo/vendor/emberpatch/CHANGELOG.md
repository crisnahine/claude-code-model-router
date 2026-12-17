# Changelog

All notable changes to this package are listed here, newest first.

## 4.8.5 (unreleased)

- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.

## 4.8.4 - 2026-02-04

- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.

## 4.8.3 - 2026-01-21

- Added an option to keep going after the first error.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.
- Documented the limits of the cache and what happens when it is full.

## 4.8.2 - 2025-12-24

- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.

## 4.8.1 - 2025-11-15

- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a case where a path with spaces was split in two.
- Documented the limits of the cache and what happens when it is full.

## 4.8.0 - 2025-10-06

- Fixed output that came out in the wrong order on some systems.
- Fixed a crash when the input held a byte order mark.

## 4.7.1 - 2025-09-05

- Fixed a crash when the input held a byte order mark.
- Sped up start-up by loading rarely used parts on demand.
- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.

## 4.7.0 - 2025-08-13

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a rare hang when two callers closed at once.

## 4.6.1 - 2025-07-23

- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.

## 4.6.0 - 2025-06-05

- The default buffer is now larger, which makes big inputs faster.
- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.

## 4.5.6 - 2025-05-16

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.

## 4.5.5 - 2025-04-13

- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 4.5.4 - 2025-03-20

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a crash when the input held a byte order mark.

## 4.5.3 - 2025-02-23

- Sped up start-up by loading rarely used parts on demand.
- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.

## 4.5.2 - 2025-01-05

- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.
- Added a way to set the retry delay per call.

## 4.5.1 - 2024-12-27

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a case where a path with spaces was split in two.

## 4.5.0 - 2024-11-03

- Added a hook that runs after each item is processed.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.4.5 - 2024-10-24

- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.
- The default buffer is now larger, which makes big inputs faster.

## 4.4.4 - 2024-09-21

- Error messages now say which field failed and why.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 4.4.3 - 2024-08-24

- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.
- Fixed output that came out in the wrong order on some systems.

