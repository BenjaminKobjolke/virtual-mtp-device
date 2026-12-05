"""Serve a local folder as a virtual MTP device ("virtual phone") over USB/IP.

usbip-python provides the virtual USB device and the MTP responder, including the
Microsoft OS "MTP" compatible ID that makes Windows bind its own MTP driver. This
module adds the folder-backed storage and the command line.
"""

import argparse
import logging
import os
import shutil
import time
from pathlib import Path

import usbip
from usbip.classes.device import MTP
from usbip.device import USBDevice

VID, PID = 0x1209, 0x0010  # pid.codes test VID/PID, also used by usbip-python's example


class FilesystemStore:
    """MTP storage backed by a folder. Paths are relative, "/"-separated, "" = root.

    Taken from usbip-python's examples/mtp_device.py (MIT, Copyright (C) 2026
    Jabez Winston).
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


def build_device(
    folder: str | Path, name: str = "Virtual Phone", serial: str = "0001"
) -> USBDevice:
    dev = USBDevice(
        VID, PID, product=name, manufacturer="virtual-mtp-device", serial=serial
    )
    dev.set_speed(usbip.SPEED_FULL)
    dev.add(MTP(FilesystemStore(folder), name=name))
    return dev


def _serve(folder: Path, name: str, port: int, serial: str, verbose: bool) -> None:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO)
    if not folder.is_dir():
        raise ValueError(f"not a folder: {folder}")
    dev = build_device(folder, name, serial)
    # 127.0.0.1 only: the folder is served read-write, keep it off the network
    dev.plug(via=usbip.USBIP("127.0.0.1", port))
    print(f"Serving {folder.resolve()} as '{name}' on 127.0.0.1:{port}, busid 1-1")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        dev.unplug()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description="Manage session-isolated virtual MTP devices."
    )
    commands = ap.add_subparsers(dest="command", required=True)

    start_parser = commands.add_parser("start", help="start and attach one session")
    start_parser.add_argument("session_id", help="stable lowercase session identifier")
    start_parser.add_argument(
        "folder", type=Path, help="storage folder owned by this session"
    )

    stop_parser = commands.add_parser("stop", help="detach and stop one session")
    stop_parser.add_argument(
        "session_id", help="the identifier used when starting the session"
    )

    serve_parser = commands.add_parser("serve", help="run the isolated USB/IP server")
    serve_parser.add_argument("folder", type=Path)
    serve_parser.add_argument("--name", default="Virtual Phone")
    serve_parser.add_argument("--port", type=int, required=True)
    serve_parser.add_argument("--serial", required=True)
    serve_parser.add_argument("--verbose", action="store_true")

    args = ap.parse_args(argv)
    if args.command == "serve":
        _serve(args.folder, args.name, args.port, args.serial, args.verbose)
        return

    from virtual_mtp_device.lifecycle import (
        CommandUsbIpController,
        ServerProcessController,
        SessionLifecycle,
    )

    local_app_data = Path(
        os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
    )
    lifecycle = SessionLifecycle(
        local_app_data / "virtual-mtp-device" / "sessions",
        ServerProcessController(),
        CommandUsbIpController(),
    )
    if args.command == "start":
        state = lifecycle.start_session(args.session_id, args.folder)
        print(
            f"Attached session '{state.session_id}' on USB/IP host port "
            f"{state.attachment_handle}."
        )
    else:
        lifecycle.stop_session(args.session_id)
        print(f"Stopped session '{args.session_id}'.")
