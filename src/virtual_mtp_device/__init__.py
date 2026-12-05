"""Serve a local folder as a virtual MTP device ("virtual phone") over USB/IP.

usbip-python provides the virtual USB device and the MTP responder, including the
Microsoft OS "MTP" compatible ID that makes Windows bind its own MTP driver. This
module adds the folder-backed storage and the command line.
"""

import argparse
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path

import usbip
from usbip.classes.device import MTP
from usbip.device import USBDevice

VID, PID = 0x1209, 0x0010  # pid.codes test VID/PID, also used by usbip-python's example
PID_FILE = Path(tempfile.gettempdir()) / "virtual-mtp-device.pid"


class FilesystemStore:
    """MTP storage backed by a folder. Paths are relative, "/"-separated, "" = root.

    Taken from usbip-python's examples/mtp_device.py (MIT, Copyright (C) 2026 Jabez Winston).
    """

    def __init__(self, root, read_only=False, description="Internal storage"):
        self.root = os.path.abspath(root)
        self.read_only = read_only
        self.description = description
        os.makedirs(self.root, exist_ok=True)

    def _real(self, path):
        return os.path.join(self.root, *[p for p in path.split("/") if p])

    def listdir(self, path):
        return sorted(os.listdir(self._real(path)))

    def stat(self, path):
        real = self._real(path)
        is_dir = os.path.isdir(real)
        st = os.stat(real)
        return (is_dir, 0 if is_dir else st.st_size, st.st_mtime)

    def read(self, path, off=0, size=None):
        with open(self._real(path), "rb") as f:
            f.seek(off)
            return f.read() if size in (None, 0xFFFFFFFF) else f.read(size)

    def write(self, path, data):
        with open(self._real(path), "wb") as f:
            f.write(data)

    def mkdir(self, path):
        os.makedirs(self._real(path), exist_ok=True)

    def remove(self, path):
        real = self._real(path)
        shutil.rmtree(real) if os.path.isdir(real) else os.remove(real)

    def rename(self, old, new):
        os.rename(self._real(old), self._real(new))

    def pwrite(self, path, offset, data):
        with open(self._real(path), "r+b") as f:
            f.seek(offset)
            f.write(data)

    def truncate(self, path, size):
        with open(self._real(path), "r+b") as f:
            f.truncate(size)

    def disk_usage(self):
        u = shutil.disk_usage(self.root)
        return (u.total, u.free)


def build_device(folder, name="Virtual Phone"):
    dev = USBDevice(VID, PID, product=name, manufacturer="virtual-mtp-device", serial="0001")
    dev.set_speed(usbip.SPEED_FULL)
    dev.add(MTP(FilesystemStore(folder), name=name))
    return dev


def main():
    ap = argparse.ArgumentParser(description="Serve a folder as a virtual MTP device over USB/IP.")
    ap.add_argument("folder", nargs="?", default="storage", help="folder to serve (default: storage)")
    ap.add_argument("--name", default="Virtual Phone", help="device name shown in Explorer")
    ap.add_argument("--port", type=int, default=3240)
    ap.add_argument("--verbose", action="store_true", help="log every MTP request")
    args = ap.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO)
    if not os.path.isdir(args.folder):
        ap.error(f"not a folder: {args.folder}")

    dev = build_device(args.folder, args.name)
    # 127.0.0.1 only: the folder is served read-write, keep it off the network
    dev.plug(via=usbip.USBIP("127.0.0.1", args.port))
    PID_FILE.write_text(str(os.getpid()))
    print(f"Serving {os.path.abspath(args.folder)} as '{args.name}' on 127.0.0.1:{args.port}, busid 1-1")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        dev.unplug()
        PID_FILE.unlink(missing_ok=True)
