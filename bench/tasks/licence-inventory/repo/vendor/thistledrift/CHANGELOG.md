# Changelog

All notable changes to this package are listed here, newest first.

## 4.11.0 (unreleased)

- Fixed a rare hang when two callers closed at once.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.10.5 - 2025-11-04

- Fixed a rare hang when two callers closed at once.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.10.4 - 2025-10-22

- The package no longer prints to standard output when it is used as a library.
- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.

## 4.10.3 - 2025-09-08

- The package no longer prints to standard output when it is used as a library.
- Fixed output that came out in the wrong order on some systems.
- Fixed a crash when the input held a byte order mark.
- Error messages now say which field failed and why.

## 4.10.2 - 2025-08-20

- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

## 4.10.1 - 2025-07-02

- Added an option to keep going after the first error.
- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.10.0 - 2025-06-12

- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a rare hang when two callers closed at once.

## 4.9.5 - 2025-05-10

- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.

## 4.9.4 - 2025-04-27

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Sped up start-up by loading rarely used parts on demand.

## 4.9.3 - 2025-03-11

- The package no longer prints to standard output when it is used as a library.
- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 4.9.2 - 2025-02-06

- The default buffer is now larger, which makes big inputs faster.
- Added a command line flag to print the version and exit.

## 4.9.1 - 2025-01-10

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed output that came out in the wrong order on some systems.

## 4.9.0 - 2024-12-07

- Fixed output that came out in the wrong order on some systems.
- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.

## 4.8.4 - 2024-11-10

- Sped up start-up by loading rarely used parts on demand.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.8.3 - 2024-10-13

- The package no longer prints to standard output when it is used as a library.
- Added a command line flag to print the version and exit.
- Error messages now say which field failed and why.

## 4.8.2 - 2024-09-14

- Added a command line flag to print the version and exit.
- Added an option to keep going after the first error.

## 4.8.1 - 2024-08-11

- Fixed a rare hang when two callers closed at once.
- Added a way to set the retry delay per call.

## 4.8.0 - 2024-07-08

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.
- Error messages now say which field failed and why.
- Fixed a rare hang when two callers closed at once.

## 4.7.0 - 2024-06-12

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.

## 4.6.1 - 2024-05-09

- The package no longer prints to standard output when it is used as a library.
- Added an option to keep going after the first error.
- Cleaned up how temporary files are removed on exit.

## 4.6.0 - 2024-04-13

- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.

## 4.5.5 - 2024-03-25

- Error messages now say which field failed and why.
- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.

