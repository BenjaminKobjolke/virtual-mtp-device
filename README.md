# virtual-mtp-device

Shows a software-only MTP device ("virtual phone") under "This PC" in Windows, backed by a
local folder. Use it to test applications that browse portable devices without a phone.

```
Explorer / app under test  ->  Windows MTP driver  ->  usbip-win2 (virtual USB host)
  -> TCP 127.0.0.1:3240  ->  usbip-python (virtual USB device + MTP responder)  ->  folder
```

## Requirements

- Windows 10/11
- [uv](https://docs.astral.sh/uv/)
- [usbip-win2](https://github.com/vadimgrn/usbip-win2) (signed driver, installed once as admin):
  `winget install --id vadimgrn.usbip-win2 -e`

## Install

```
install.bat
```

## Use

```
start.bat [folder]     serve [folder] (default: storage\) as "Virtual Phone" and attach it
stop.bat               detach and stop
tools\check.bat        exit 1 unless the device and every file of storage\ show in the Shell namespace
```

The folder is served read-write: deleting or copying files in Explorer changes it. The server
listens on 127.0.0.1 only.

`storage\` holds sample files: nested folders, a Unicode file name and an empty folder
(`storage\Empty folder`; git drops empty folders, so `start.bat` creates it).

## Tests

```
uv run pytest
```

The tests drive the device through usbip-python's in-process MTP host; no driver needed.

## Licenses

MIT, see `LICENSE`. `FilesystemStore` is taken from usbip-python's `examples/mtp_device.py` (MIT).
