# Changelog

All notable changes to this package are listed here, newest first.

## 4.12.0 (unreleased)

- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.

## 4.11.3 - 2022-03-02

- Added a command line flag to print the version and exit.
- Cleaned up how temporary files are removed on exit.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.11.2 - 2022-02-23

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.

## 4.11.1 - 2022-01-03

- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.

## 4.11.0 - 2021-12-17

- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.
- Cleaned up how temporary files are removed on exit.
- Fixed a crash when the input held a byte order mark.

## 4.10.5 - 2021-11-23

- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.

## 4.10.4 - 2021-10-06

- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a case where a path with spaces was split in two.

## 4.10.3 - 2021-09-06

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a hook that runs after each item is processed.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a typo in a log message that made it hard to search for.

## 4.10.2 - 2021-08-16

- Documented the limits of the cache and what happens when it is full.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added an option to keep going after the first error.

## 4.10.1 - 2021-07-11

- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

## 4.10.0 - 2021-06-16

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.

## 4.9.4 - 2021-05-17

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.

## 4.9.3 - 2021-04-26

- Cleaned up how temporary files are removed on exit.
- Sped up start-up by loading rarely used parts on demand.

## 4.9.2 - 2021-03-24

- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 4.9.1 - 2021-02-15

- Reading a file with a very long first line no longer uses a lot of memory.
- Added a hook that runs after each item is processed.
- Fixed a case where a path with spaces was split in two.

## 4.9.0 - 2021-01-13

- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.

## 4.8.2 - 2020-12-24

- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 4.8.1 - 2020-11-16

- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.

## 4.8.0 - 2020-10-17

- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.

## 4.7.3 - 2020-09-10

- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.

