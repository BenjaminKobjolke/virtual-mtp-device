"""Coordinate isolated virtual MTP servers and their matching host attachments."""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Protocol

SESSION_ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")
DEFAULT_FIRST_PORT = 3240
PORT_COUNT = 100
USBIP_HOST = "127.0.0.1"
USBIP_BUS_ID = "1-1"
SERVER_START_TIMEOUT_SECONDS = 30


class ProcessController(Protocol):
    def start(self, folder: Path, port: int, serial: str) -> int: ...

    def terminate(self, pid: int) -> None: ...


class UsbIpController(Protocol):
    def attach(self, host: str, port: int, bus_id: str) -> str: ...

    def detach(self, attachment_handle: str) -> None: ...


@dataclass(frozen=True)
class SessionState:
    session_id: str
    storage_folder: Path
    port: int
    serial: str
    pid: int
    attachment_handle: str | None
    state_path: Path

    def save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        values = asdict(self)
        values["storage_folder"] = str(self.storage_folder)
        values["state_path"] = str(self.state_path)
        temporary_path = self.state_path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(values), encoding="utf-8")
        temporary_path.replace(self.state_path)

    @classmethod
    def load(cls, state_path: Path) -> SessionState:
        values = json.loads(state_path.read_text(encoding="utf-8"))
        return cls(
            session_id=values["session_id"],
            storage_folder=Path(values["storage_folder"]),
            port=int(values["port"]),
            serial=values["serial"],
            pid=int(values["pid"]),
            attachment_handle=values["attachment_handle"],
            state_path=state_path,
        )


class ServerProcessController:
    """Start a detached server process and stop only the recorded process ID."""

    def start(self, folder: Path, port: int, serial: str) -> int:
        command = [
            sys.executable,
            "-m",
            "virtual_mtp_device",
            "serve",
            str(folder),
            "--port",
            str(port),
            "--serial",
            serial,
        ]
        creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        deadline = time.monotonic() + SERVER_START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(
                    f"virtual MTP server exited with code {process.returncode}"
                )
            try:
                with socket.create_connection((USBIP_HOST, port), timeout=0.25):
                    return process.pid
            except OSError:
                time.sleep(0.25)
        self.terminate(process.pid)
        raise TimeoutError(f"virtual MTP server did not start on port {port}")

    def terminate(self, pid: int) -> None:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                check=True,
                capture_output=True,
                text=True,
            )
        else:
            os.kill(pid, 15)


class CommandUsbIpController:
    """Run usbip-win2 and retain its returned host-side port as the handle."""

    def __init__(self, executable: str = "usbip") -> None:
        self.executable = executable

    def attach(self, host: str, port: int, bus_id: str) -> str:
        result = subprocess.run(
            [
                self.executable,
                "--tcp-port",
                str(port),
                "attach",
                "-r",
                host,
                "-b",
                bus_id,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        match = re.search(
            r"successfully attached to port\s+(\d+)",
            result.stdout,
            re.IGNORECASE,
        )
        if match is None:
            raise RuntimeError(
                "usbip attach succeeded without reporting its attachment port"
            )
        return match.group(1)

    def detach(self, attachment_handle: str) -> None:
        subprocess.run(
            [self.executable, "detach", "-p", attachment_handle],
            check=True,
            capture_output=True,
            text=True,
        )


class SessionLifecycle:
    """Start, persist, and stop sessions without touching another session."""

    def __init__(
        self,
        state_directory: Path,
        process: ProcessController,
        usbip: UsbIpController,
        first_port: int = DEFAULT_FIRST_PORT,
    ) -> None:
        self.state_directory = Path(state_directory)
        self.process = process
        self.usbip = usbip
        self.first_port = first_port

    def start_session(self, session_id: str, folder: Path) -> SessionState:
        self._validate_session_id(session_id)
        storage_folder = Path(folder).resolve()
        if not storage_folder.is_dir():
            raise ValueError(f"not a folder: {storage_folder}")

        state_path = self._state_path(session_id)
        if state_path.exists():
            raise ValueError(f"session is already running: {session_id}")

        port = self._reserve_port(session_id)
        serial = session_id
        try:
            pid = self.process.start(storage_folder, port, serial)
        except Exception:
            self._release_port(session_id, port)
            raise
        state = SessionState(
            session_id, storage_folder, port, serial, pid, None, state_path
        )
        attachment_handle: str | None = None
        try:
            state.save()
            attachment_handle = self.usbip.attach(USBIP_HOST, port, USBIP_BUS_ID)
            state = SessionState(
                session_id,
                storage_folder,
                port,
                serial,
                pid,
                attachment_handle,
                state_path,
            )
            state.save()
            return state
        except Exception:
            try:
                if attachment_handle is not None:
                    self.usbip.detach(attachment_handle)
                self.process.terminate(pid)
            except Exception:
                # Preserve PID-only state so a later targeted stop can retry cleanup.
                raise
            state_path.unlink(missing_ok=True)
            self._release_port(session_id, port)
            raise

    def stop_session(self, session_id: str) -> None:
        self._validate_session_id(session_id)
        state_path = self._state_path(session_id)
        if not state_path.exists():
            return
        state = SessionState.load(state_path)
        if state.attachment_handle is not None:
            self.usbip.detach(state.attachment_handle)
            state = replace(state, attachment_handle=None)
            state.save()
        self.process.terminate(state.pid)
        state_path.unlink(missing_ok=True)
        self._release_port(session_id, state.port)

    def get_session(self, session_id: str) -> SessionState | None:
        self._validate_session_id(session_id)
        state_path = self._state_path(session_id)
        return SessionState.load(state_path) if state_path.exists() else None

    def _reserve_port(self, session_id: str) -> int:
        self.state_directory.mkdir(parents=True, exist_ok=True)
        for port in range(self.first_port, self.first_port + PORT_COUNT):
            lock_path = self._port_lock_path(port)
            if lock_path.exists():
                continue
            with socket.socket() as candidate:
                try:
                    candidate.bind((USBIP_HOST, port))
                except OSError:
                    continue
            try:
                with lock_path.open("x", encoding="utf-8") as lease:
                    lease.write(session_id)
                return port
            except FileExistsError:
                continue
        raise RuntimeError("no free USB/IP server port is available")

    def _release_port(self, session_id: str, port: int) -> None:
        lock_path = self._port_lock_path(port)
        if lock_path.exists() and lock_path.read_text(encoding="utf-8") == session_id:
            lock_path.unlink()

    def _port_lock_path(self, port: int) -> Path:
        return self.state_directory / f"port-{port}.lock"

    def _state_path(self, session_id: str) -> Path:
        return self.state_directory / f"{session_id}.json"

    @staticmethod
    def _validate_session_id(session_id: str) -> None:
        if SESSION_ID_PATTERN.fullmatch(session_id) is None:
            raise ValueError(
                "session ID must use 1-64 lowercase letters, digits, '_' or '-' "
                "and start with a letter or digit"
            )
