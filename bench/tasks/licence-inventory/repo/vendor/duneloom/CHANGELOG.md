# Changelog

All notable changes to this package are listed here, newest first.

## 3.14.3 (unreleased)

- The default buffer is now larger, which makes big inputs faster.
- Added a command line flag to print the version and exit.

## 3.14.2 - 2025-10-16

- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.
- Documented the limits of the cache and what happens when it is full.

## 3.14.1 - 2025-09-14

- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.

## 3.14.0 - 2025-08-08

- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- The default buffer is now larger, which makes big inputs faster.

## 3.13.1 - 2025-07-20

- Fixed a typo in a log message that made it hard to search for.
- Reading a file with a very long first line no longer uses a lot of memory.

## 3.13.0 - 2025-06-24

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a crash when the input held a byte order mark.
- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.

## 3.12.6 - 2025-05-17

- Fixed output that came out in the wrong order on some systems.
- Cleaned up how temporary files are removed on exit.

## 3.12.5 - 2025-04-26

- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 3.12.4 - 2025-03-13

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.

## 3.12.3 - 2025-02-28

- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.

## 3.12.2 - 2025-01-23

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Documented the limits of the cache and what happens when it is full.
- The package no longer prints to standard output when it is used as a library.

## 3.12.1 - 2024-12-24

- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 3.12.0 - 2024-11-21

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.
- Error messages now say which field failed and why.

## 3.11.6 - 2024-10-25

- Added an option to keep going after the first error.
- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.

## 3.11.5 - 2024-09-11

- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Documented the limits of the cache and what happens when it is full.

## 3.11.4 - 2024-08-25

- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.

## 3.11.3 - 2024-07-14

- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 3.11.2 - 2024-06-23

- Error messages now say which field failed and why.
- Documented the limits of the cache and what happens when it is full.

## 3.11.1 - 2024-05-09

- Added an option to keep going after the first error.
- The default buffer is now larger, which makes big inputs faster.

## 3.11.0 - 2024-04-22

- The default buffer is now larger, which makes big inputs faster.
- Sped up start-up by loading rarely used parts on demand.
- The package no longer prints to standard output when it is used as a library.

## 3.10.1 - 2024-03-27

- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.
- Fixed a typo in a log message that made it hard to search for.

