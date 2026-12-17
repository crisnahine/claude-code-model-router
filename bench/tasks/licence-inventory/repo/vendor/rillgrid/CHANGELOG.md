# Changelog

All notable changes to this package are listed here, newest first.

## 1.11.0 (unreleased)

- Added a hook that runs after each item is processed.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.10.5 - 2025-01-28

- Tests now run in a random order to catch hidden dependencies between them.
- Sped up start-up by loading rarely used parts on demand.

## 1.10.4 - 2024-12-07

- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

## 1.10.3 - 2024-11-18

- Fixed a crash when the input held a byte order mark.
- Error messages now say which field failed and why.

## 1.10.2 - 2024-10-23

- Added a hook that runs after each item is processed.
- The package no longer prints to standard output when it is used as a library.
- Added an option to keep going after the first error.

## 1.10.1 - 2024-09-28

- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.10.0 - 2024-08-06

- Error messages now say which field failed and why.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 1.9.4 - 2024-07-13

- Added an option to keep going after the first error.
- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.

## 1.9.3 - 2024-06-04

- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.
- Added a way to set the retry delay per call.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.9.2 - 2024-05-02

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The package no longer prints to standard output when it is used as a library.

## 1.9.1 - 2024-04-19

- The default buffer is now larger, which makes big inputs faster.
- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.
- Added a way to set the retry delay per call.

## 1.9.0 - 2024-03-01

- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 1.8.6 - 2024-02-07

- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.

## 1.8.5 - 2024-01-12

- Added an option to keep going after the first error.
- Cleaned up how temporary files are removed on exit.

## 1.8.4 - 2023-12-11

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

## 1.8.3 - 2023-11-14

- Added a hook that runs after each item is processed.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.

## 1.8.2 - 2023-10-01

- Cleaned up how temporary files are removed on exit.
- Added an option to keep going after the first error.

## 1.8.1 - 2023-09-02

- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 1.8.0 - 2023-08-17

- Added an option to keep going after the first error.
- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.

## 1.7.5 - 2023-07-12

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.
- Added an option to keep going after the first error.

## 1.7.4 - 2023-06-17

- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 1.7.3 - 2023-05-12

- Added a command line flag to print the version and exit.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed output that came out in the wrong order on some systems.
- Error messages now say which field failed and why.

