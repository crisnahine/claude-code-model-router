# Changelog

All notable changes to this package are listed here, newest first.

## 4.11.0 (unreleased)

- Added a way to set the retry delay per call.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.10.8 - 2026-06-23

- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.

## 4.10.7 - 2026-05-02

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a case where a path with spaces was split in two.
- Fixed output that came out in the wrong order on some systems.
- Documented the limits of the cache and what happens when it is full.

## 4.10.6 - 2026-04-26

- Added a way to set the retry delay per call.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.10.5 - 2026-03-08

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.

## 4.10.4 - 2026-02-11

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.

## 4.10.3 - 2026-01-19

- Fixed a typo in a log message that made it hard to search for.
- Documented the limits of the cache and what happens when it is full.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.10.2 - 2025-12-05

- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.10.1 - 2025-11-28

- Added a way to set the retry delay per call.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.

## 4.10.0 - 2025-10-20

- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.

## 4.9.0 - 2025-09-06

- Fixed output that came out in the wrong order on some systems.
- Added a way to set the retry delay per call.
- Added a hook that runs after each item is processed.

## 4.8.4 - 2025-08-04

- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.

## 4.8.3 - 2025-07-21

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a typo in a log message that made it hard to search for.
- Error messages now say which field failed and why.
- Added a way to set the retry delay per call.

## 4.8.2 - 2025-06-10

- Tests now run in a random order to catch hidden dependencies between them.
- The default buffer is now larger, which makes big inputs faster.

## 4.8.1 - 2025-05-23

- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.

## 4.8.0 - 2025-04-21

- Fixed output that came out in the wrong order on some systems.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.7.0 - 2025-03-07

- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Error messages now say which field failed and why.

## 4.6.6 - 2025-02-27

- Sped up start-up by loading rarely used parts on demand.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

## 4.6.5 - 2025-01-16

- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.

## 4.6.4 - 2024-12-27

- The package no longer prints to standard output when it is used as a library.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.6.3 - 2024-11-19

- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.

