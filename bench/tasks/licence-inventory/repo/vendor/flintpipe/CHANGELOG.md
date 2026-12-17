# Changelog

All notable changes to this package are listed here, newest first.

## 1.7.2 (unreleased)

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 1.7.1 - 2026-05-09

- Fixed a crash when the input held a byte order mark.
- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.

## 1.7.0 - 2026-04-13

- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.
- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.

## 1.6.5 - 2026-03-22

- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.

## 1.6.4 - 2026-02-21

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 1.6.3 - 2026-01-28

- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.

## 1.6.2 - 2025-12-19

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.
- Error messages now say which field failed and why.

## 1.6.1 - 2025-11-21

- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.

## 1.6.0 - 2025-10-10

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.

## 1.5.4 - 2025-09-07

- Fixed a typo in a log message that made it hard to search for.
- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.

## 1.5.3 - 2025-08-01

- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.

## 1.5.2 - 2025-07-06

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.
- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.

## 1.5.1 - 2025-06-11

- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 1.5.0 - 2025-05-13

- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.

## 1.4.2 - 2025-04-19

- Added an option to keep going after the first error.
- Added a hook that runs after each item is processed.

## 1.4.1 - 2025-03-03

- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.
- Fixed a typo in a log message that made it hard to search for.

## 1.4.0 - 2025-02-04

- Fixed a crash when the input held a byte order mark.
- Documented the limits of the cache and what happens when it is full.

## 1.3.5 - 2025-01-26

- Error messages now say which field failed and why.
- Fixed a typo in a log message that made it hard to search for.
- Documented the limits of the cache and what happens when it is full.

## 1.3.4 - 2024-12-05

- Reading a file with a very long first line no longer uses a lot of memory.
- Cleaned up how temporary files are removed on exit.

## 1.3.3 - 2024-11-03

- Cleaned up how temporary files are removed on exit.
- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.
- Tests now run in a random order to catch hidden dependencies between them.

## 1.3.2 - 2024-10-03

- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.3.1 - 2024-09-03

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added a way to set the retry delay per call.

