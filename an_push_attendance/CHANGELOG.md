# Changelog

## [18.0.1.1.4] - 2026-02-18
### Added
- Smart buttons on device user form: Fingerprints, Face Templates, Biometric Data, Pictures, Attendance counts with click-through views

### Changed
- Device Time Zone default now uses admin user (uid=2) timezone instead of current user

### Fixed
- Device form: computed count fields no longer warn on unsaved records (NewId guard)

## [18.0.1.1.2] - 2026-02-11
### Added
- New "First In / Last Out" attendance policy type: first punch of the day = check-in, last punch = check-out, all intermediate punches = repeated

## [18.0.1.1.1] - 2026-02-11
### Fixed
- USERPIC/BIOPHOTO parser: changed `split()` to `split('\t')` for correct tab-separated field parsing
- Added logging warnings for: missing PIN/FileName, device user not found, missing Content (previously all silent returns)
- Added error logging to `_process_operation_log` exception handlers (previously swallowed all errors silently)

## [18.0.1.1.0] - 2026-02-10
### Added
- Operation log parser now handles `BIOPHOTO PIN` records (newer ZKTeco devices send BIOPHOTO instead of USERPIC for user photos)
- "Reprocess" server action on operation log list view to re-process selected logs

### Fixed
- USERPIC/BIOPHOTO not saving: Content was on a separate line from the header, so the parser skipped it (user.picture created with empty content, no image computed)
- Operation log parser now joins multi-line USERPIC/BIOPHOTO records before processing

## [18.0.1.0.8] - 2026-02-10
### Added
- `major_ver`, `minor_ver`, `format` fields on `biometric.data` model to store BIODATA algorithm version metadata
- BIODATA parsers now extract and store MajorVer, MinorVer, Format from device data (previously discarded)

### Fixed
- BIODATA transfer between devices (error -30) caused by missing version metadata (MajorVer/MinorVer/Format sent as zeros)

## [18.0.1.0.7] - 2026-02-10
### Fixed
- Dashboard model changed from `models.Model` with `_auto=False` to `models.AbstractModel` (eliminates "relation does not exist" errors)
- Operation log cleanup SQL: PostgreSQL does not support `LIMIT` in `DELETE` statements, fixed with subquery pattern

## [18.0.1.0.6] - 2026-02-10
### Fixed
- BIODATA unique constraint: added `no` field so multiple fingerprints per user are stored separately instead of overwriting each other
- Fixed `get_bio_type_display` to use correct ZKTeco BIODATA Type mappings (1=Fingerprint, 2=Face, 9=Face, etc.)

### Added
- Face templates from BIODATA (Type=2, Type=9) are now cross-saved to `face.template` model (same as fingerprints are cross-saved to `fingerprint.template`)
- `no` field on `biometric.data` model for biometric slot number

## [18.0.1.0.5] - 2026-02-10
### Changed
- Combined two separate attendance crons into one pipeline running daily at 5 AM
- `process_to_attendance_process()` now uses batch processing (5000 records per batch) with commits to prevent memory issues and hanging
- `process_to_hr_attendance()` now marks overlapping/skipped records to prevent re-processing on subsequent runs

### Fixed
- Cron hanging on large databases: records are now processed in batches with intermediate commits
- Overlapping attendance records were never marked, causing them to be re-queried every cron run (growing performance problem)
- Old separate crons are automatically deactivated on module upgrade

## [18.0.1.0.4] - 2026-02-10
### Changed
- Recheck Attendance wizard now processes employees in background with live progress bar
- No longer blocks the UI during processing

### Added
- Real-time progress tracking using Odoo bus notifications
- OWL progress component showing: progress bar, current employee, record count, errors
- Background thread processing for large employee batches
- Added `bus` module dependency for real-time notifications
