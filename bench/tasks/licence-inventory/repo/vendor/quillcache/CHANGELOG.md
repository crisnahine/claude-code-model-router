# Changelog

All notable changes to this package are listed here, newest first.

## 2.13.0 (unreleased)

- Tests now run in a random order to catch hidden dependencies between them.
- Added a hook that runs after each item is processed.

## 2.12.9 - 2023-05-24

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 2.12.8 - 2023-04-08

- Fixed a case where a path with spaces was split in two.
- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.12.7 - 2023-03-24

- Cleaned up how temporary files are removed on exit.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.12.6 - 2023-02-09

- Tests now run in a random order to catch hidden dependencies between them.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 2.12.5 - 2023-01-09

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 2.12.4 - 2022-12-23

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.
- Documented the limits of the cache and what happens when it is full.

## 2.12.3 - 2022-11-13

- Fixed a typo in a log message that made it hard to search for.
- Added a way to set the retry delay per call.

## 2.12.2 - 2022-10-14

- Fixed a case where a path with spaces was split in two.
- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a hook that runs after each item is processed.

## 2.12.1 - 2022-09-16

- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.

## 2.12.0 - 2022-08-15

- Fixed a typo in a log message that made it hard to search for.
- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.

## 2.11.5 - 2022-07-19

- Error messages now say which field failed and why.
- Added a way to set the retry delay per call.
- Sped up start-up by loading rarely used parts on demand.
- Added a command line flag to print the version and exit.

## 2.11.4 - 2022-06-14

- Error messages now say which field failed and why.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 2.11.3 - 2022-05-24

- Fixed a rare hang when two callers closed at once.
- Error messages now say which field failed and why.
- Fixed a typo in a log message that made it hard to search for.

## 2.11.2 - 2022-04-20

- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 2.11.1 - 2022-03-03

- Sped up start-up by loading rarely used parts on demand.
- Documented the limits of the cache and what happens when it is full.
- Added a way to set the retry delay per call.

## 2.11.0 - 2022-02-15

- Fixed a crash when the input held a byte order mark.
- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.
- Added an option to keep going after the first error.

## 2.10.1 - 2022-01-16

- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.
- Sped up start-up by loading rarely used parts on demand.

## 2.10.0 - 2021-12-24

- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.

