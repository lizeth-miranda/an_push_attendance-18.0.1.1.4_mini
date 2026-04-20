# Missing Features Plan - ZKTeco PUSH SDK

Based on SDK V3.2.0 User Manual and V2.0.1 Communication Protocol.
Both v18 and v13 modules need these changes applied.

---

## HIGH PRIORITY

### 1. ATTPHOTO - Attendance Photo Processing
**Status:** Stub exists, not implemented
**What:** Devices with cameras send attendance photos (captured during punch) via `POST /iclock/cdata?table=ATTPHOTO`
**Format:**
```
PIN=YYYYMMDDHHNNSS-UserPIN
SN=device_serial
size=photo_size
CMD=uploadphoto\0[BINARY IMAGE DATA]
```
**Need:**
- New model `attendance.photo` (device_id, pin, timestamp, user_id, photo binary, size, cmd_type)
- Implement `_process_att_photo()` in `attendance_device.py`
- Parse PIN format: `DATETIME-U` (success) or `DATETIME` (failed verification)
- Store binary JPG image data
- Link to attendance.record if matching timestamp+PIN
- Views: kanban (with image preview), list, form
- Smart button on device form and attendance record form

### 2. OPLOG Records Parsing (Admin Operation Events)
**Status:** Not parsed - silently ignored inside OPERLOG
**What:** Operation log records like power on/off, alarm, enrollment, deletion events
**Format in OPERLOG POST:**
```
OPLOG 0 0 2026-02-10 22:10:00 0 0 0 0
```
Fields: `OpCode AdminID DateTime Obj1 Obj2 Obj3 Obj4`
**OpCodes:** 0=PowerOn, 1=PowerOff, 2=AuthFail, 3=Alarm, 4=EnterMenu, 5=ChangeSettings, 6=EnrollFP, 7=EnrollPasswd, 8=EnrollCard, 9=DeleteUser, 10=DeleteFP, 30=EnrollUser, 37=ChangeUser
**Need:**
- Add `OPLOG` to `record_prefixes` tuple in `process_log_content()`
- New method `_process_oplog_record()` or store in existing operation.log with parsed fields
- Optional: new model `device.event` with opcode, admin_id, timestamp, objects 1-4
- Useful for audit trail (who enrolled/deleted users on device)

### 3. DATA DELETE FACE - Delete Face Template from Device
**Status:** Missing command
**What:** Send command to delete face template for a user
**Command:** `DATA DELETE FACE PIN=%d`
**Need:**
- Add `delete_face` to command_type selection in commands module
- Add `action_delete_face()` method
- Generate command: `DATA DELETE FACE PIN={pin}`

### 4. DATA DELETE USERPIC - Delete User Picture from Device
**Status:** Missing command
**What:** Send command to delete user picture on device
**Command:** `DATA DELETE USERPIC PIN=%d`
**Need:**
- Add `delete_userpic` to command_type selection in commands module
- Add `action_delete_userpic()` method
- Generate command: `DATA DELETE USERPIC PIN={pin}`

### 5. CLEAR PHOTO - Clear All Attendance Photos on Device
**Status:** Missing command
**What:** Clear all captured attendance photos from device storage
**Command:** `CLEAR PHOTO`
**Need:**
- Add `clear_photo` to command_type selection
- Add button on device form
- Generate command: `CLEAR PHOTO`

### 6. ComKey Authentication
**Status:** Not implemented - any device can connect
**What:** Device sends `ComKey=XXXXXXXX` param in every request when `IsPushComKey=1`
**How it works:**
- Default key is `88888888`
- Server can change it via `SET OPTION PushComKey=newkey`
- Device includes `&ComKey=value` in all HTTP requests
**Need:**
- Add `com_key` field on `attendance.device` (default `88888888`)
- Add `com_key_enabled` boolean field
- Validate ComKey in controller on every request
- Reject requests with wrong/missing ComKey when enabled
- Command to set ComKey on device: `SET OPTION IsPushComKey=1` + `SET OPTION PushComKey=XXXX`

---

## MEDIUM PRIORITY

### 7. PutFile - Send Files / Firmware Upgrade
**Status:** Missing
**What:** Push files to device (including firmware .tgz packages)
**Command:** `PutFile http://server/path/file.tgz /mnt/mtdblock/`
**Need:**
- File upload wizard in Odoo (upload binary, store as attachment)
- Generate download URL accessible by device
- Command: `PutFile {url} {dest_path}`
- Device downloads file via HTTP from server
- For firmware: device auto-extracts .tgz files

### 8. DATA QUERY FINGERTMP - Pull Fingerprint Templates
**Status:** Missing
**What:** Query fingerprint templates from device on demand
**Commands:**
- `DATA QUERY FINGERTMP PIN=%d\tFID=%d` (specific)
- `DATA QUERY FINGERTMP PIN=%d` (all for user)
- `DATA QUERY FINGERTMP` (all templates)
**Need:**
- Add `query_fingertmp` to command_type selection
- Handle response in devicecmd (device POSTs FP data back)

### 9. DATA QUERY ATTPHOTO - Pull Attendance Photos
**Status:** Missing
**What:** Query attendance photos by time range
**Command:** `DATA QUERY ATTPHOTO StartTime=%s\tEndTime=%s`
**Need:**
- Add `query_attphoto` to command_type selection
- Handle binary response data

### 10. DATA UPDATE/DELETE WORKCODE - Work Code Management
**Status:** Missing
**What:** Manage work codes (department transfer codes) on device
**Commands:**
- `DATA UPDATE WORKCODE CODE=%d\tName=%s`
- `DATA DELETE WORKCODE CODE=%d`
- `DATA DELETE WORKCODE` (delete all)
**Need:**
- New model `device.workcode` (code, name, device_id)
- Commands to push/delete work codes
- Sync from Odoo to device

---

## LOW PRIORITY (TFT / Access Control Specific)

### 11. TIMEZONE / Lockout Schedules
- `DATA UPDATE TIMEZONE TZID=%d\tTIME=%s`
- `DATA DELETE TIMEZONE TZID=%d`
- `DATA UPDATE AccGroup ID=%d Verify=%d Validholiday=0 TZ=%d`
- For access control door scheduling

### 12. Bell Schedules
- `UPDATE BELL BellID=%d\tTime=%s\tMusicID=%d\tVolume=%d\t...`
- `DELETE BELL BellID=%d`
- Ring bell at scheduled times

### 13. Shortcut Key Setup
- `UPDATE SHORTKEY keyID=%d\tkeyFun=%d\tstateCode=%d\t...`
- Configure F1-F8 function keys on device

### 14. USEREXTINFO - Extended User Info
- `DATA UPDATE USEREXTINFO PIN=%d\tRecheckMin=%d\tLockoutOverride=%d`
- Per-user FP threshold, recheck interval, lockout override

### 15. JobCode / TipCode Management
- `DATA UPDATE JOBCODEGROUP ID=%d\tName=%s\tEnable=%d`
- `DATA UPDATE JOBCODE Number=%d\tName=%s\tJobCodeGroupId=%d`
- `DATA UPDATE TIPCODE ID=%d\tName=%s\tEnable=%d`
- Enhanced work code with categories

### 16. Self Service
- Handle `GET /iclock/cdata?table=SELFSERVICEDATA&PIN=%d&ServiceNum=%d`
- Respond with display data (CSV or menu items)
- Multi-step dialogue with user on device screen

### 17. View Last Punch
- Handle `GET /iclock/cdata?type=LastPunch&PIN=%d`
- Return: `status=0\nname=%s\tpin=%s\tstate=%s\tworkcode=%s\tdate=%s\ttime=%s`

### 18. Manually Add Punches
- Allow admin on device to add manual punches
- Handle the POST data from device

### 19. CLEAR ALL USERINFO / CLEAR ALL BELL / RESET ALL FUNCKEYS / RESET ALL TIMEZONE
- Additional clear/reset commands for TFT devices

---

## Version Tracking
- v18 base: `/Users/ahmednour/Documents/GitHub/MyOdooApps/an_push_attendance/`
- v18 commands: `/Users/ahmednour/Documents/GitHub/MyOdooApps/an_push_attendance_commands/`
- v13 base: `/Users/ahmednour/Documents/Odoo/Odoo13/custom/an_push_attendance/`
- All changes must be applied to BOTH v18 and v13

## Notes
- ATTPHOTO is the biggest gap - photos are lost if device has camera
- ComKey is important for security in production
- TFT-specific features (11-19) only needed for advanced access control setups
- Always test with actual device after implementing - protocol docs may have inconsistencies
