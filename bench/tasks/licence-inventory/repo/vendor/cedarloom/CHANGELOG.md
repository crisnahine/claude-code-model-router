# Changelog

All notable changes to this package are listed here, newest first.

## 2.16.9 (unreleased)

- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.

## 2.16.8 - 2023-09-13

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Fixed output that came out in the wrong order on some systems.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.16.7 - 2023-08-12

- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.16.6 - 2023-07-04

- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.

## 2.16.5 - 2023-06-26

- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.
- The default buffer is now larger, which makes big inputs faster.
- Added a way to set the retry delay per call.

## 2.16.4 - 2023-05-23

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 2.16.3 - 2023-04-15

- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.

## 2.16.2 - 2023-03-26

- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.

## 2.16.1 - 2023-02-15

- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.16.0 - 2023-01-22

- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.

## 2.15.5 - 2022-12-12

- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 2.15.4 - 2022-11-15

- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.15.3 - 2022-10-14

- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.15.2 - 2022-09-10

- Added a command line flag to print the version and exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.

## 2.15.1 - 2022-08-28

- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.
- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.

## 2.15.0 - 2022-07-21

- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.

## 2.14.4 - 2022-06-11

- Fixed a crash when the input held a byte order mark.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 2.14.3 - 2022-05-16

- Fixed a case where a path with spaces was split in two.
- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.

## 2.14.2 - 2022-04-06

- Tests now run in a random order to catch hidden dependencies between them.
- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.

