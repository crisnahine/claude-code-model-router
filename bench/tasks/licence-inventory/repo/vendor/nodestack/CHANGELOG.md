# Changelog

All notable changes to this package are listed here, newest first.

## 3.11.0 (unreleased)

- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 3.10.1 - 2025-09-16

- Cleaned up how temporary files are removed on exit.
- Added a hook that runs after each item is processed.
- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.

## 3.10.0 - 2025-08-22

- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.

## 3.9.5 - 2025-07-17

- Error messages now say which field failed and why.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.

## 3.9.4 - 2025-06-14

- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.
- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.

## 3.9.3 - 2025-05-21

- Fixed a rare hang when two callers closed at once.
- Fixed output that came out in the wrong order on some systems.

## 3.9.2 - 2025-04-21

- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.

## 3.9.1 - 2025-03-18

- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.

## 3.9.0 - 2025-02-12

- Cleaned up how temporary files are removed on exit.
- Added a way to set the retry delay per call.

## 3.8.0 - 2025-01-12

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.

## 3.7.3 - 2024-12-11

- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a rare hang when two callers closed at once.
- Fixed a typo in a log message that made it hard to search for.

## 3.7.2 - 2024-11-07

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.

## 3.7.1 - 2024-10-23

- Fixed output that came out in the wrong order on some systems.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a case where a path with spaces was split in two.
- Fixed a crash when the input held a byte order mark.

## 3.7.0 - 2024-09-22

- Added an option to keep going after the first error.
- Cleaned up how temporary files are removed on exit.

## 3.6.2 - 2024-08-25

- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.

## 3.6.1 - 2024-07-15

- The default buffer is now larger, which makes big inputs faster.
- Documented the limits of the cache and what happens when it is full.
- Added a hook that runs after each item is processed.

## 3.6.0 - 2024-06-04

- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.
- Added a way to set the retry delay per call.

## 3.5.0 - 2024-05-15

- The default buffer is now larger, which makes big inputs faster.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.

## 3.4.4 - 2024-04-09

- Added a command line flag to print the version and exit.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.

## 3.4.3 - 2024-03-01

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.

