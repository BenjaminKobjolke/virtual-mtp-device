# virtual-mtp-device — plan

## Goal

Show a software-only MTP device ("virtual phone") in Windows under "This PC", backed by a local
folder, so applications that browse portable devices can be tested without hardware.

Windows only: no WSL, no Linux VM, no custom kernel.

First consumer: fman todo 18870 (upstream issue
[#632](https://github.com/mherrmann/fman/issues/632), browsing USB phones through the Windows
Shell namespace), which is blocked because no phone is available.

## How it works

```
Windows Explorer / app under test
        |  Shell namespace, WPD
Microsoft MTP driver (WpdMtp)
        |
usbip-win2            signed virtual USB host driver, attaches to 127.0.0.1
        |  TCP 3240, USB/IP
usbip-python          USB/IP server, virtual USB device (pure Python)
        |  bulk in, bulk out, interrupt endpoints
pymtpd responder      MTP sessions, storages, objects
        |
storage root folder   test files
```

One Python process plus one signed driver.

## Components

| Component | Role | State |
|---|---|---|
| [vadimgrn/usbip-win2](https://github.com/vadimgrn/usbip-win2) | Windows USB/IP client driver | Signed release, no test-signing mode. Client only. |
| [jabezwinston/usbip-python](https://github.com/jabezwinston/usbip-python) (PyPI `usbip` 0.7.0) | Virtual USB device over USB/IP | Pure Python, runs on Windows. Includes an MTP responder (`usbip.classes.device.MTP`) with the MS OS `MTP` compatible ID. |
| ~~[ali1234/pymtpd](https://github.com/ali1234/pymtpd)~~ | ~~MTP responder~~ | Not needed: usbip-python has MTP (see `docs/SPIKE_RESULT.md`). |

New code in this project: a folder-backed store, the CLI and the batch files.

## Unverified (Phase 1 settles these)

- `usbip-python` attaches through `usbip-win2` on this PC and carries bulk transfers.
- The `pymtpd` license allows reuse (not checked yet). If not: port the operation set from
  [uMTP-Responder](https://github.com/viveris/uMTP-Responder) or
  [cmtp-responder](https://github.com/cmtp-responder/cmtp-responder) instead.
- Windows' MTP driver accepts the pymtpd responder. Its README targets Linux hosts.
- How Windows binds `WpdMtp` to the device: still-image class 6/1/1 descriptors or a Microsoft
  OS descriptor with compatible ID `MTP`.

## Phase 1 — spike

Stop at the first step that fails and record why in `docs/SPIKE_RESULT.md`.

1. Install the signed `usbip-win2` release (admin prompt, installs a driver).
2. `uv init`, add `usbip`. Run one of its example devices, then
   `usbip.exe attach -r 127.0.0.1 -b 1-1`. Check: the device appears in Device Manager.
3. Check the `pymtpd` license. Vendor or depend on its responder modules (`responder.py`,
   `packets.py`, `storage.py`, `object.py`, `filesystem.py`, `handlemanager.py`, `constants.py`).
4. Write the glue: MTP descriptors and an endpoint adapter feeding bulk-out data to the
   responder and its answers to bulk-in.
5. Check: device listed under "This PC"; folders open in Explorer; this lists it too:
   `(New-Object -ComObject Shell.Application).NameSpace(17).Items() | Select-Object Name`

Fallback if steps 2–5 cannot be made to work: the WSL2 chain (custom kernel with `USB_GADGET` and
`USBIP_VUDC`, `uMTP-Responder`, same `usbip-win2` client). Not Windows only, shares its kernel
with Docker Desktop.

## Phase 2 — project shape (only after the spike works)

```
pyproject.toml           uv project, dependency: usbip
src/virtual_mtp_device/  glue + CLI
install.bat              uv sync; print the usbip-win2 install step
start.bat [folder]       serve [folder] (default: storage\) as a virtual phone and attach it
stop.bat                 detach and stop
storage/                 sample files: nested folders, one Unicode name, one empty folder
tests/                   responder tests against a temp folder, no driver needed
tools/check.bat          asserts the device and its sample files are visible through the Shell namespace
README.md                requirements, install, start/stop
```

`tools/check.bat` exits non-zero when the device or a sample file is missing.

## Phase 3 — use it

Answer the open question on fman todo 18870: no phone, use this project as the reproducer, with
the `start.bat` / `stop.bat` steps.

## Not planned

- Fault injection (slow transfers, disconnect mid-transfer, storage full), multiple devices,
  files over 4 GB. Add when a test needs one; the responder is our own process, so it is cheap
  later.
- `WpdWudfSampleDriver`: not MTP, archived UMDF 1 sample, needs test-signing on Windows 11.
- A native driver (UDE) or a VIIPER/GKMD port. More work for the same result.
- Phone-specific behaviour: locked screen, vendor MTP quirks. Only a real phone shows those.
