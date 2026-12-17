# Changelog

All notable changes to this package are listed here, newest first.

## 3.15.0 (unreleased)

- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.

## 3.14.3 - 2023-08-10

- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.14.2 - 2023-07-08

- Added an option to keep going after the first error.
- The default buffer is now larger, which makes big inputs faster.

## 3.14.1 - 2023-06-07

- Fixed a typo in a log message that made it hard to search for.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.14.0 - 2023-05-24

- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 3.13.5 - 2023-04-10

- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.

## 3.13.4 - 2023-03-15

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 3.13.3 - 2023-02-06

- The default buffer is now larger, which makes big inputs faster.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.13.2 - 2023-01-17

- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.13.1 - 2022-12-25

- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 3.13.0 - 2022-11-11

- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a case where a path with spaces was split in two.

## 3.12.2 - 2022-10-11

- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.

## 3.12.1 - 2022-09-14

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.
- Added a command line flag to print the version and exit.

## 3.12.0 - 2022-08-27

- Documented the limits of the cache and what happens when it is full.
- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.
- Fixed a crash when the input held a byte order mark.

## 3.11.0 - 2022-07-16

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a crash when the input held a byte order mark.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added a way to set the retry delay per call.

## 3.10.1 - 2022-06-22

- Added a way to set the retry delay per call.
- Error messages now say which field failed and why.

## 3.10.0 - 2022-05-14

- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.
- Documented the limits of the cache and what happens when it is full.

## 3.9.5 - 2022-04-23

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.

## 3.9.4 - 2022-03-19

- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.9.3 - 2022-02-03

- The package no longer prints to standard output when it is used as a library.
- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.

## 3.9.2 - 2022-01-12

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed output that came out in the wrong order on some systems.

## 3.9.1 - 2021-12-23

- Documented the limits of the cache and what happens when it is full.
- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

