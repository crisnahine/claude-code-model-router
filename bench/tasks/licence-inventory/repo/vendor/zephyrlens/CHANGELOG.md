# Changelog

All notable changes to this package are listed here, newest first.

## 4.7.0 (unreleased)

- Added a way to set the retry delay per call.
- Error messages now say which field failed and why.

## 4.6.1 - 2025-11-04

- The package no longer prints to standard output when it is used as a library.
- Added a command line flag to print the version and exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed output that came out in the wrong order on some systems.

## 4.6.0 - 2025-10-19

- Fixed a typo in a log message that made it hard to search for.
- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.
- Sped up start-up by loading rarely used parts on demand.

## 4.5.5 - 2025-09-17

- The default buffer is now larger, which makes big inputs faster.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.5.4 - 2025-08-12

- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.

## 4.5.3 - 2025-07-21

- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.

## 4.5.2 - 2025-06-14

- Fixed a typo in a log message that made it hard to search for.
- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.

## 4.5.1 - 2025-05-16

- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.
- Added a way to set the retry delay per call.

## 4.5.0 - 2025-04-09

- Added a command line flag to print the version and exit.
- Reading a file with a very long first line no longer uses a lot of memory.
- Cleaned up how temporary files are removed on exit.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.4.4 - 2025-03-11

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.

## 4.4.3 - 2025-02-02

- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.
- Added a command line flag to print the version and exit.

## 4.4.2 - 2025-01-12

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.

## 4.4.1 - 2024-12-13

- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.

## 4.4.0 - 2024-11-25

- The package no longer prints to standard output when it is used as a library.
- Added an option to keep going after the first error.

## 4.3.4 - 2024-10-21

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.

## 4.3.3 - 2024-09-01

- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.

## 4.3.2 - 2024-08-04

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a way to set the retry delay per call.
- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.

## 4.3.1 - 2024-07-19

- Fixed a typo in a log message that made it hard to search for.
- Fixed a crash when the input held a byte order mark.
- Added a command line flag to print the version and exit.

## 4.3.0 - 2024-06-16

- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a crash when the input held a byte order mark.

## 4.2.2 - 2024-05-03

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- The default buffer is now larger, which makes big inputs faster.

## 4.2.1 - 2024-04-28

- Cleaned up how temporary files are removed on exit.
- Sped up start-up by loading rarely used parts on demand.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a typo in a log message that made it hard to search for.

