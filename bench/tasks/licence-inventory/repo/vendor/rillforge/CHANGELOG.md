# Changelog

All notable changes to this package are listed here, newest first.

## 2.10.0 (unreleased)

- Documented the limits of the cache and what happens when it is full.
- Added a command line flag to print the version and exit.

## 2.9.8 - 2025-10-20

- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.
- Added a command line flag to print the version and exit.

## 2.9.7 - 2025-09-03

- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.
- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 2.9.6 - 2025-08-22

- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 2.9.5 - 2025-07-21

- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.9.4 - 2025-06-06

- Added support for a newer runtime and dropped the oldest one we supported.
- The package no longer prints to standard output when it is used as a library.

## 2.9.3 - 2025-05-10

- Added support for a newer runtime and dropped the oldest one we supported.
- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- The package no longer prints to standard output when it is used as a library.

## 2.9.2 - 2025-04-14

- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a command line flag to print the version and exit.
- The package no longer prints to standard output when it is used as a library.

## 2.9.1 - 2025-03-22

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.

## 2.9.0 - 2025-02-25

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The package no longer prints to standard output when it is used as a library.
- Added a command line flag to print the version and exit.
- Sped up start-up by loading rarely used parts on demand.

## 2.8.5 - 2025-01-01

- Fixed a rare hang when two callers closed at once.
- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.8.4 - 2024-12-18

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.

## 2.8.3 - 2024-11-16

- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.
- Fixed output that came out in the wrong order on some systems.

## 2.8.2 - 2024-10-22

- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.

## 2.8.1 - 2024-09-26

- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.

## 2.8.0 - 2024-08-11

- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.7.2 - 2024-07-20

- Fixed a rare hang when two callers closed at once.
- Added a way to set the retry delay per call.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 2.7.1 - 2024-06-17

- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

## 2.7.0 - 2024-05-08

- Added a command line flag to print the version and exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.6.0 - 2024-04-04

- Fixed a case where a path with spaces was split in two.
- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.

