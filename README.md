# virtual-mtp-device

Shows a software-only MTP device ("virtual phone") under "This PC" in Windows, backed by a
local folder. Use it to test applications that browse portable devices without a phone.

```
Explorer / app under test  ->  Windows MTP driver  ->  usbip-win2 (virtual USB host)
  -> allocated TCP port on 127.0.0.1  ->  usbip-python (virtual USB device + MTP responder)  ->  folder
```

## Requirements

- Windows 10/11
- [uv](https://docs.astral.sh/uv/)
- [usbip-win2](https://github.com/vadimgrn/usbip-win2) with the `--tcp-port` CLI option
  (signed driver, installed once as admin):
  `winget install --id vadimgrn.usbip-win2 -e`

## Install

```
install.bat
```

## Use

```
start.bat fman-run-42 "D:\mtp-sessions\fman-run-42"
stop.bat fman-run-42
tools\check.bat "D:\mtp-sessions\fman-run-42"
```

The caller chooses a stable session ID and owns its storage folder. Use the same ID to stop that
session. IDs contain 1–64 lowercase letters, digits, underscores or hyphens, beginning with a
letter or digit. The start and stop commands can be launched by an automation process:

```bat
call start.bat automation-2026-12-05 "D:\mtp-sessions\automation-2026-12-05"
call stop.bat automation-2026-12-05
```

Each running session gets its own state file, server process, serial number and available USB/IP
server port. The host attachment port returned by `usbip` is saved with that session, so stopping
an unknown or already-stopped ID is safe and stopping one session does not detach other USB/IP
devices. If startup fails after the server starts, that session's process is stopped and its state
is removed. Session state is stored under the current user's local application data folder.

The folder is served read-write: deleting or copying files in Explorer changes it. Each server
listens on 127.0.0.1 only.

`storage\` holds sample files: nested folders and a Unicode file name. The optional
`tools\check.bat` command checks that the named folder's files appear in the Windows Shell.

## Tests

```
uv run pytest
```

The tests drive the device through usbip-python's in-process MTP host; no driver needed.

## Licenses

MIT, see `LICENSE`. `FilesystemStore` is taken from usbip-python's `examples/mtp_device.py` (MIT).
