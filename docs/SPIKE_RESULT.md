# Spike result (2026-12-05)

## Settled

- **usbip-python already has MTP.** PyPI `usbip` 0.7.0 ships `usbip.classes.device.MTP`
  (MTP 1.1 responder, still-image interface 6/1/1, Microsoft OS descriptor with compatible ID
  `MTP`, on by default) and `examples/mtp_device.py`. The plan's "No MTP" was out of date.
- **pymtpd is not needed.** No glue layer, no FunctionFS port. pymtpd is GPLv3+, which also
  no longer matters.
- **WpdMtp binding:** usbip-python advertises both the 6/1/1 class and the MS OS `MTP`
  compatible ID, so either binding path is covered.
- The responder serves a folder over real TCP (127.0.0.1:3240) and through the in-process
  loopback host: listing, Unicode names, empty folders, download and upload work
  (`tests/test_device.py`, manual TCP smoke test).

## Windows (usbip-win2 0.9.8.1, installed with winget)

- `start.bat` attaches the device; "Virtual Phone" is listed under "This PC".
- `tools\check.bat` passes: the device and every file of `storage\`, including the Unicode name
  and the empty folder, are visible through the Shell namespace.

- `stop.bat` detaches the device and stops the server.

Spike passed.
