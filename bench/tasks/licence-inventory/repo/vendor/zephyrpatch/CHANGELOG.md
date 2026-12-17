# Changelog

All notable changes to this package are listed here, newest first.

## 4.15.0 (unreleased)

- Sped up start-up by loading rarely used parts on demand.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.14.8 - 2022-06-08

- Fixed a case where a path with spaces was split in two.
- Added a way to set the retry delay per call.

## 4.14.7 - 2022-05-07

- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.

## 4.14.6 - 2022-04-26

- Error messages now say which field failed and why.
- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.

## 4.14.5 - 2022-03-14

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.

## 4.14.4 - 2022-02-21

- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.
- Added a way to set the retry delay per call.

## 4.14.3 - 2022-01-09

- Added support for a newer runtime and dropped the oldest one we supported.
- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.

## 4.14.2 - 2021-12-27

- Fixed a typo in a log message that made it hard to search for.
- Fixed a crash when the input held a byte order mark.

## 4.14.1 - 2021-11-06

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The package no longer prints to standard output when it is used as a library.

## 4.14.0 - 2021-10-19

- Reading a file with a very long first line no longer uses a lot of memory.
- Added a hook that runs after each item is processed.

## 4.13.2 - 2021-09-15

- Added an option to keep going after the first error.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a crash when the input held a byte order mark.

## 4.13.1 - 2021-08-19

- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.
- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.

## 4.13.0 - 2021-07-12

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 4.12.6 - 2021-06-24

- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.

## 4.12.5 - 2021-05-03

- Added a command line flag to print the version and exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.

## 4.12.4 - 2021-04-20

- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.
- Documented the limits of the cache and what happens when it is full.
- Fixed a rare hang when two callers closed at once.

## 4.12.3 - 2021-03-17

- Fixed a rare hang when two callers closed at once.
- Added a hook that runs after each item is processed.
- Fixed a crash when the input held a byte order mark.

## 4.12.2 - 2021-02-15

- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.

## 4.12.1 - 2021-01-23

- Sped up start-up by loading rarely used parts on demand.
- Fixed a crash when the input held a byte order mark.

## 4.12.0 - 2020-12-19

- The package no longer prints to standard output when it is used as a library.
- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 4.11.4 - 2020-11-03

- Tests now run in a random order to catch hidden dependencies between them.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.11.3 - 2020-10-13

- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.
- The default buffer is now larger, which makes big inputs faster.

