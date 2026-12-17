# Changelog

All notable changes to this package are listed here, newest first.

## 4.15.3 (unreleased)

- Documented the limits of the cache and what happens when it is full.
- Added an option to keep going after the first error.

## 4.15.2 - 2023-02-03

- Cleaned up how temporary files are removed on exit.
- Added a way to set the retry delay per call.

## 4.15.1 - 2023-01-25

- The package no longer prints to standard output when it is used as a library.
- Added a way to set the retry delay per call.
- Documented the limits of the cache and what happens when it is full.
- Fixed a rare hang when two callers closed at once.

## 4.15.0 - 2022-12-19

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.

## 4.14.2 - 2022-11-18

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.

## 4.14.1 - 2022-10-27

- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.

## 4.14.0 - 2022-09-23

- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.

## 4.13.5 - 2022-08-23

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.13.4 - 2022-07-13

- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a way to set the retry delay per call.

## 4.13.3 - 2022-06-03

- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.

## 4.13.2 - 2022-05-16

- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.
- Fixed a case where a path with spaces was split in two.
- Cleaned up how temporary files are removed on exit.

## 4.13.1 - 2022-04-13

- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a way to set the retry delay per call.
- Added a command line flag to print the version and exit.

## 4.13.0 - 2022-03-07

- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.

## 4.12.0 - 2022-02-11

- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.

## 4.11.5 - 2022-01-12

- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.

## 4.11.4 - 2021-12-08

- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.

## 4.11.3 - 2021-11-19

- Added a way to set the retry delay per call.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.

## 4.11.2 - 2021-10-05

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a crash when the input held a byte order mark.
- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.11.1 - 2021-09-07

- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.
- Fixed a case where a path with spaces was split in two.

## 4.11.0 - 2021-08-28

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.10.6 - 2021-07-24

- Fixed a crash when the input held a byte order mark.
- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- Added a command line flag to print the version and exit.

