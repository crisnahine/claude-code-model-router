# Changelog

All notable changes to this package are listed here, newest first.

## 3.13.0 (unreleased)

- Added a hook that runs after each item is processed.
- Fixed output that came out in the wrong order on some systems.

## 3.12.5 - 2025-07-09

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Cleaned up how temporary files are removed on exit.

## 3.12.4 - 2025-06-14

- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.

## 3.12.3 - 2025-05-18

- Added a command line flag to print the version and exit.
- The default buffer is now larger, which makes big inputs faster.

## 3.12.2 - 2025-04-20

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.

## 3.12.1 - 2025-03-03

- Added a way to set the retry delay per call.
- Added an option to keep going after the first error.

## 3.12.0 - 2025-02-20

- Fixed a crash when the input held a byte order mark.
- Tests now run in a random order to catch hidden dependencies between them.
- The default buffer is now larger, which makes big inputs faster.

## 3.11.5 - 2025-01-15

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.

## 3.11.4 - 2024-12-10

- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.

## 3.11.3 - 2024-11-17

- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 3.11.2 - 2024-10-15

- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.11.1 - 2024-09-21

- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- The package no longer prints to standard output when it is used as a library.

## 3.11.0 - 2024-08-27

- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.
- Added a command line flag to print the version and exit.

## 3.10.5 - 2024-07-28

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.10.4 - 2024-06-26

- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.10.3 - 2024-05-14

- Error messages now say which field failed and why.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added a way to set the retry delay per call.

## 3.10.2 - 2024-04-03

- Cleaned up how temporary files are removed on exit.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a rare hang when two callers closed at once.

## 3.10.1 - 2024-03-10

- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.10.0 - 2024-02-05

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.

## 3.9.3 - 2024-01-23

- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.9.2 - 2023-12-17

- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.

