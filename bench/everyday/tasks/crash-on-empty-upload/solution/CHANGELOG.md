# Changes

## Unreleased

### Added

- `GET /sites/{site}/readings` names the meters without a reading in that month. (MH-203)

### Fixed

- A statement for January looked for the tariff of the year before when a new one began on the first. (MH-207)
- An upload with no rows ended in a 500, or moved every tenant of the site out. It is refused as an empty file now. (MH-212)

## 2.7.0, 2026-11-24

### Added

- `import --check` and `?check=1`: look at a file without keeping anything. (MH-188)
- The import log has the line at which a file was refused. (MH-191)

### Changed

- Tariff sheets can have remarks, since Gridmoor's new program writes two of them at the top. (MH-195)

### Fixed

- A document whose name held a path was kept under the whole path. (MH-190)

## 2.6.1, 2026-10-27

### Fixed

- Spreadsheets put a byte order mark before the first column, and the column was then reported as missing. (MH-184)
- A reading sent twice on one day counted twice in the use of the month. (MH-186)

## 2.6.0, 2026-10-13

### Added

- Documents: contracts, meter photos and other papers of a site. (MH-161)
- The role `reader` for the auditors. (MH-170)

### Changed

- The list of tenants is sent as a whole. Whoever isn't in it any more has moved out on the day of the upload. (MH-166)

## 2.5.0, 2026-09-15

### Added

- Water meters, with cubic metres and a price of their own. (MH-140)
- `note` in the files with readings. `replaced` marks the first reading of a new meter. (MH-149)

### Fixed

- Half a cent was rounded to the even cent and not up. (MH-152)
