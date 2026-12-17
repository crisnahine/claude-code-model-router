# Changelog

All notable changes to this package are listed here, newest first.

## 2.10.5 (unreleased)

- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.

## 2.10.4 - 2023-12-02

- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.

## 2.10.3 - 2023-11-14

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- Error messages now say which field failed and why.

## 2.10.2 - 2023-10-26

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.

## 2.10.1 - 2023-09-28

- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.10.0 - 2023-08-18

- Added a hook that runs after each item is processed.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

## 2.9.3 - 2023-07-24

- Fixed a crash when the input held a byte order mark.
- The package no longer prints to standard output when it is used as a library.

## 2.9.2 - 2023-06-11

- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 2.9.1 - 2023-05-28

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.

## 2.9.0 - 2023-04-08

- Fixed output that came out in the wrong order on some systems.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.8.2 - 2023-03-12

- Tests now run in a random order to catch hidden dependencies between them.
- Added a hook that runs after each item is processed.
- Fixed output that came out in the wrong order on some systems.

## 2.8.1 - 2023-02-21

- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.

## 2.8.0 - 2023-01-12

- Fixed a rare hang when two callers closed at once.
- Added a command line flag to print the version and exit.

## 2.7.3 - 2022-12-22

- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 2.7.2 - 2022-11-27

- Added support for a newer runtime and dropped the oldest one we supported.
- The default buffer is now larger, which makes big inputs faster.

## 2.7.1 - 2022-10-06

- Fixed output that came out in the wrong order on some systems.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a case where a path with spaces was split in two.

## 2.7.0 - 2022-09-14

- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.

## 2.6.0 - 2022-08-26

- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.5.0 - 2022-07-06

- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.
- Sped up start-up by loading rarely used parts on demand.

## 2.4.2 - 2022-06-17

- Sped up start-up by loading rarely used parts on demand.
- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.

