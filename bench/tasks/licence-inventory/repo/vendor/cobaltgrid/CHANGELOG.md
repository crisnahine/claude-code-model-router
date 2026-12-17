# Changelog

All notable changes to this package are listed here, newest first.

## 1.16.0 (unreleased)

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.

## 1.15.2 - 2023-11-01

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.
- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.15.1 - 2023-10-20

- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.

## 1.15.0 - 2023-09-02

- The default buffer is now larger, which makes big inputs faster.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.

## 1.14.3 - 2023-08-18

- Fixed a rare hang when two callers closed at once.
- Added a hook that runs after each item is processed.

## 1.14.2 - 2023-07-18

- Added a hook that runs after each item is processed.
- The package no longer prints to standard output when it is used as a library.

## 1.14.1 - 2023-06-14

- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.

## 1.14.0 - 2023-05-11

- Added a command line flag to print the version and exit.
- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.13.5 - 2023-04-17

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.

## 1.13.4 - 2023-03-23

- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.13.3 - 2023-02-05

- Added a command line flag to print the version and exit.
- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.

## 1.13.2 - 2023-01-12

- Added an option to keep going after the first error.
- Added a hook that runs after each item is processed.
- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.

## 1.13.1 - 2022-12-16

- Reading a file with a very long first line no longer uses a lot of memory.
- Cleaned up how temporary files are removed on exit.

## 1.13.0 - 2022-11-06

- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.

## 1.12.6 - 2022-10-04

- Sped up start-up by loading rarely used parts on demand.
- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 1.12.5 - 2022-09-18

- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.12.4 - 2022-08-12

- Tests now run in a random order to catch hidden dependencies between them.
- Added a way to set the retry delay per call.
- Added a command line flag to print the version and exit.

## 1.12.3 - 2022-07-09

- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.
- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.

## 1.12.2 - 2022-06-15

- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.12.1 - 2022-05-07

- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.

## 1.12.0 - 2022-04-19

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.

## 1.11.4 - 2022-03-14

- Fixed a case where a path with spaces was split in two.
- Documented the limits of the cache and what happens when it is full.
- Cleaned up how temporary files are removed on exit.
- Reading a file with a very long first line no longer uses a lot of memory.

