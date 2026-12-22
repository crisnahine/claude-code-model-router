# Changelog

All notable changes to this package are listed here, newest first.

## 4.11.0 (unreleased)

- Fixed a rare hang when two callers closed at once.
- Fixed a crash when the input held a byte order mark.

## 4.10.4 - 2024-02-25

- Fixed a crash when the input held a byte order mark.
- Fixed output that came out in the wrong order on some systems.

## 4.10.3 - 2024-01-15

- Tests now run in a random order to catch hidden dependencies between them.
- Added an option to keep going after the first error.

## 4.10.2 - 2023-12-25

- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.10.1 - 2023-11-23

- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

## 4.10.0 - 2023-10-20

- Added a way to set the retry delay per call.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 4.9.4 - 2023-09-19

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- The package no longer prints to standard output when it is used as a library.
- Cleaned up how temporary files are removed on exit.

## 4.9.3 - 2023-08-06

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a typo in a log message that made it hard to search for.

## 4.9.2 - 2023-07-16

- Added a command line flag to print the version and exit.
- The package no longer prints to standard output when it is used as a library.
- The default buffer is now larger, which makes big inputs faster.

## 4.9.1 - 2023-06-08

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.9.0 - 2023-05-24

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Error messages now say which field failed and why.

## 4.8.0 - 2023-04-25

- Documented the limits of the cache and what happens when it is full.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a typo in a log message that made it hard to search for.

## 4.7.3 - 2023-03-23

- The default buffer is now larger, which makes big inputs faster.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.7.2 - 2023-02-11

- Sped up start-up by loading rarely used parts on demand.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.

## 4.7.1 - 2023-01-10

- Sped up start-up by loading rarely used parts on demand.
- Fixed a case where a path with spaces was split in two.
- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.7.0 - 2022-12-01

- Added a way to set the retry delay per call.
- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.

## 4.6.1 - 2022-11-15

- Fixed a case where a path with spaces was split in two.
- Documented the limits of the cache and what happens when it is full.

## 4.6.0 - 2022-10-20

- Added a way to set the retry delay per call.
- Error messages now say which field failed and why.
- The default buffer is now larger, which makes big inputs faster.

## 4.5.5 - 2022-09-26

- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.

## 4.5.4 - 2022-08-03

- Documented the limits of the cache and what happens when it is full.
- Added an option to keep going after the first error.
- Sped up start-up by loading rarely used parts on demand.

## 4.5.3 - 2022-07-07

- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- Fixed output that came out in the wrong order on some systems.

