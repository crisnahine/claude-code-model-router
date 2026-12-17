# Changelog

All notable changes to this package are listed here, newest first.

## 2.13.4 (unreleased)

- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.13.3 - 2024-01-20

- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Sped up start-up by loading rarely used parts on demand.

## 2.13.2 - 2023-12-24

- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a hook that runs after each item is processed.

## 2.13.1 - 2023-11-17

- Added a hook that runs after each item is processed.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

## 2.13.0 - 2023-10-07

- Fixed output that came out in the wrong order on some systems.
- Fixed a typo in a log message that made it hard to search for.

## 2.12.5 - 2023-09-02

- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.
- Cleaned up how temporary files are removed on exit.

## 2.12.4 - 2023-08-14

- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.
- The package no longer prints to standard output when it is used as a library.

## 2.12.3 - 2023-07-10

- Fixed a typo in a log message that made it hard to search for.
- Fixed a rare hang when two callers closed at once.

## 2.12.2 - 2023-06-21

- Sped up start-up by loading rarely used parts on demand.
- Added a command line flag to print the version and exit.

## 2.12.1 - 2023-05-19

- Added a command line flag to print the version and exit.
- Fixed output that came out in the wrong order on some systems.

## 2.12.0 - 2023-04-17

- Fixed a rare hang when two callers closed at once.
- Added a way to set the retry delay per call.

## 2.11.6 - 2023-03-22

- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.
- Cleaned up how temporary files are removed on exit.

## 2.11.5 - 2023-02-01

- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.
- Added a command line flag to print the version and exit.

## 2.11.4 - 2023-01-19

- Error messages now say which field failed and why.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.11.3 - 2022-12-27

- Added a hook that runs after each item is processed.
- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.
- Documented the limits of the cache and what happens when it is full.

## 2.11.2 - 2022-11-05

- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.

## 2.11.1 - 2022-10-07

- Reading a file with a very long first line no longer uses a lot of memory.
- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.

## 2.11.0 - 2022-09-06

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed output that came out in the wrong order on some systems.
- Added a command line flag to print the version and exit.

## 2.10.2 - 2022-08-11

- Added an option to keep going after the first error.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

## 2.10.1 - 2022-07-07

- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.

## 2.10.0 - 2022-06-26

- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.
- Error messages now say which field failed and why.

