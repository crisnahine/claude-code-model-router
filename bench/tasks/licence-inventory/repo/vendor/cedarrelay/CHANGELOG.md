# Changelog

All notable changes to this package are listed here, newest first.

## 4.17.0 (unreleased)

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 4.16.4 - 2026-02-19

- Fixed a crash when the input held a byte order mark.
- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Cleaned up how temporary files are removed on exit.

## 4.16.3 - 2026-01-18

- Added a command line flag to print the version and exit.
- Added an option to keep going after the first error.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.16.2 - 2025-12-12

- Sped up start-up by loading rarely used parts on demand.
- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.
- Error messages now say which field failed and why.

## 4.16.1 - 2025-11-18

- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.
- Fixed a crash when the input held a byte order mark.

## 4.16.0 - 2025-10-16

- Error messages now say which field failed and why.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.15.0 - 2025-09-01

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 4.14.1 - 2025-08-11

- Added a way to set the retry delay per call.
- Fixed a rare hang when two callers closed at once.
- Fixed a crash when the input held a byte order mark.
- Fixed output that came out in the wrong order on some systems.

## 4.14.0 - 2025-07-20

- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.

## 4.13.3 - 2025-06-28

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.13.2 - 2025-05-26

- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.
- Error messages now say which field failed and why.

## 4.13.1 - 2025-04-08

- Added a hook that runs after each item is processed.
- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.13.0 - 2025-03-14

- Added a command line flag to print the version and exit.
- Error messages now say which field failed and why.

## 4.12.6 - 2025-02-01

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.
- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.

## 4.12.5 - 2025-01-03

- The package no longer prints to standard output when it is used as a library.
- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.

## 4.12.4 - 2024-12-03

- Fixed a typo in a log message that made it hard to search for.
- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.

## 4.12.3 - 2024-11-14

- Cleaned up how temporary files are removed on exit.
- Fixed output that came out in the wrong order on some systems.
- Fixed a crash when the input held a byte order mark.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.12.2 - 2024-10-28

- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.
- Sped up start-up by loading rarely used parts on demand.

## 4.12.1 - 2024-09-18

- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.
- Tests now run in a random order to catch hidden dependencies between them.

