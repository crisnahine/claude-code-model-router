# Changelog

All notable changes to this package are listed here, newest first.

## 2.9.0 (unreleased)

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed output that came out in the wrong order on some systems.

## 2.8.7 - 2025-07-21

- Added a hook that runs after each item is processed.
- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.

## 2.8.6 - 2025-06-26

- Reading a file with a very long first line no longer uses a lot of memory.
- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 2.8.5 - 2025-05-04

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 2.8.4 - 2025-04-04

- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.
- Fixed a typo in a log message that made it hard to search for.

## 2.8.3 - 2025-03-01

- The default buffer is now larger, which makes big inputs faster.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 2.8.2 - 2025-02-01

- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.8.1 - 2025-01-13

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

## 2.8.0 - 2024-12-16

- The package no longer prints to standard output when it is used as a library.
- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.

## 2.7.5 - 2024-11-23

- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.

## 2.7.4 - 2024-10-09

- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.
- The default buffer is now larger, which makes big inputs faster.

## 2.7.3 - 2024-09-10

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 2.7.2 - 2024-08-08

- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a case where a path with spaces was split in two.

## 2.7.1 - 2024-07-03

- Fixed output that came out in the wrong order on some systems.
- Cleaned up how temporary files are removed on exit.
- Added a hook that runs after each item is processed.
- Fixed a crash when the input held a byte order mark.

## 2.7.0 - 2024-06-17

- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.

## 2.6.1 - 2024-05-10

- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.

## 2.6.0 - 2024-04-24

- Added a command line flag to print the version and exit.
- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.

## 2.5.0 - 2024-03-11

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 2.4.2 - 2024-02-13

- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.
- Fixed a rare hang when two callers closed at once.

## 2.4.1 - 2024-01-11

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed output that came out in the wrong order on some systems.

