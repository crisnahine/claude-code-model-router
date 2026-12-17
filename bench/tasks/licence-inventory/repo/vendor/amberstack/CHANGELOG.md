# Changelog

All notable changes to this package are listed here, newest first.

## 4.13.0 (unreleased)

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a hook that runs after each item is processed.

## 4.12.1 - 2025-02-17

- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.

## 4.12.0 - 2025-01-12

- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.

## 4.11.1 - 2024-12-10

- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- Cleaned up how temporary files are removed on exit.

## 4.11.0 - 2024-11-18

- The default buffer is now larger, which makes big inputs faster.
- Documented the limits of the cache and what happens when it is full.
- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 4.10.1 - 2024-10-09

- Sped up start-up by loading rarely used parts on demand.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.10.0 - 2024-09-23

- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.

## 4.9.6 - 2024-08-12

- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.
- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.

## 4.9.5 - 2024-07-05

- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.

## 4.9.4 - 2024-06-19

- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.

## 4.9.3 - 2024-05-06

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added an option to keep going after the first error.

## 4.9.2 - 2024-04-10

- Sped up start-up by loading rarely used parts on demand.
- Added a way to set the retry delay per call.

## 4.9.1 - 2024-03-26

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a hook that runs after each item is processed.
- Documented the limits of the cache and what happens when it is full.

## 4.9.0 - 2024-02-21

- Fixed output that came out in the wrong order on some systems.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 4.8.1 - 2024-01-09

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.

## 4.8.0 - 2023-12-27

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.

## 4.7.4 - 2023-11-17

- The default buffer is now larger, which makes big inputs faster.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 4.7.3 - 2023-10-17

- Added a command line flag to print the version and exit.
- Fixed output that came out in the wrong order on some systems.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.7.2 - 2023-09-26

- Reading a file with a very long first line no longer uses a lot of memory.
- Added a hook that runs after each item is processed.
- Fixed output that came out in the wrong order on some systems.

## 4.7.1 - 2023-08-21

- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.

## 4.7.0 - 2023-07-04

- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 4.6.1 - 2023-06-07

- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.

