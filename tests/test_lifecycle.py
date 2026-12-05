"""Session lifecycle tests use fake process and USB/IP collaborators only."""

import json
import subprocess
from unittest.mock import patch

import pytest

from virtual_mtp_device.lifecycle import CommandUsbIpController, SessionLifecycle


class FakeProcessController:
    def __init__(self):
        self.started = []
        self.terminated = []
        self.fail_start = False
        self.fail_terminate_once = False

    def start(self, folder, port, serial):
        if self.fail_start:
            raise RuntimeError("server failed")
        pid = 100 + len(self.started)
        self.started.append((folder, port, serial, pid))
        return pid

    def terminate(self, pid):
        if self.fail_terminate_once:
            self.fail_terminate_once = False
            raise RuntimeError("termination failed")
        self.terminated.append(pid)


class FakeUsbIpController:
    def __init__(self):
        self.attached = []
        self.detached = []
        self.fail_attach = False

    def attach(self, host, port, bus_id):
        if self.fail_attach:
            raise RuntimeError("attach failed")
        handle = f"attachment-{len(self.attached)}"
        self.attached.append((host, port, bus_id, handle))
        return handle

    def detach(self, handle):
        self.detached.append(handle)


def make_lifecycle(tmp_path):
    process = FakeProcessController()
    usbip = FakeUsbIpController()
    lifecycle = SessionLifecycle(tmp_path / "sessions", process, usbip, first_port=3240)
    return lifecycle, process, usbip


def start_session(lifecycle, tmp_path, session_id, folder_name):
    folder = tmp_path / folder_name
    folder.mkdir()
    return lifecycle.start_session(session_id, folder)


def test_sessions_get_isolated_state_and_endpoints(tmp_path):
    lifecycle, process, usbip = make_lifecycle(tmp_path)

    first = start_session(lifecycle, tmp_path, "fman-run-1", "one")
    second = start_session(lifecycle, tmp_path, "fman-run-2", "two")

    assert first.state_path != second.state_path
    assert first.port != second.port
    assert first.serial != second.serial
    assert process.started[0][0] == tmp_path / "one"
    assert process.started[1][0] == tmp_path / "two"
    assert {item[1] for item in usbip.attached} == {first.port, second.port}


def test_stopping_one_session_only_detaches_and_terminates_that_session(tmp_path):
    lifecycle, process, usbip = make_lifecycle(tmp_path)
    first = start_session(lifecycle, tmp_path, "first", "one")
    second = start_session(lifecycle, tmp_path, "second", "two")

    lifecycle.stop_session("first")

    assert usbip.detached == [first.attachment_handle]
    assert process.terminated == [first.pid]
    assert lifecycle.get_session("second") == second


def test_stop_retry_after_termination_failure_does_not_detach_twice(tmp_path):
    lifecycle, process, usbip = make_lifecycle(tmp_path)
    session = start_session(lifecycle, tmp_path, "retry", "folder")
    process.fail_terminate_once = True

    with pytest.raises(RuntimeError, match="termination failed"):
        lifecycle.stop_session("retry")

    saved_after_detach = lifecycle.get_session("retry")
    assert saved_after_detach is not None
    assert saved_after_detach.attachment_handle is None

    lifecycle.stop_session("retry")

    assert usbip.detached == [session.attachment_handle]
    assert process.terminated == [session.pid]
    assert lifecycle.get_session("retry") is None


def test_stopping_unknown_or_stopped_session_is_safe(tmp_path):
    lifecycle, process, usbip = make_lifecycle(tmp_path)

    lifecycle.stop_session("missing")
    session = start_session(lifecycle, tmp_path, "known", "folder")
    lifecycle.stop_session("known")
    lifecycle.stop_session("known")

    assert usbip.detached == [session.attachment_handle]
    assert process.terminated == [session.pid]


def test_attach_failure_cleans_up_only_the_partial_session(tmp_path):
    lifecycle, process, usbip = make_lifecycle(tmp_path)
    usbip.fail_attach = True

    with pytest.raises(RuntimeError, match="attach failed"):
        start_session(lifecycle, tmp_path, "failed", "folder")

    assert len(process.terminated) == 1
    assert usbip.detached == []
    assert lifecycle.get_session("failed") is None
    assert list((tmp_path / "sessions").glob("*.json")) == []


def test_server_start_failure_leaves_no_state_or_usbip_attachment(tmp_path):
    lifecycle, process, usbip = make_lifecycle(tmp_path)
    process.fail_start = True

    with pytest.raises(RuntimeError, match="server failed"):
        start_session(lifecycle, tmp_path, "failed", "folder")

    assert usbip.attached == []
    assert usbip.detached == []
    assert list((tmp_path / "sessions").glob("*.json")) == []


def test_session_state_is_typed_json_with_exact_attachment_handle(tmp_path):
    lifecycle, _, _ = make_lifecycle(tmp_path)
    session = start_session(lifecycle, tmp_path, "stable-id", "folder")

    saved = json.loads(session.state_path.read_text())
    assert saved["session_id"] == "stable-id"
    assert saved["attachment_handle"] == session.attachment_handle


def test_session_id_is_validated_before_creating_process_or_state(tmp_path):
    lifecycle, process, _ = make_lifecycle(tmp_path)
    folder = tmp_path / "folder"
    folder.mkdir()

    with pytest.raises(ValueError, match="session ID"):
        lifecycle.start_session("../outside", folder)

    assert process.started == []
    assert not (tmp_path / "sessions").exists()


def test_usbip_controller_uses_custom_tcp_port_and_returns_targeted_handle():
    result = subprocess.CompletedProcess(
        args=[], returncode=0, stdout="successfully attached to port 12\n", stderr=""
    )
    with patch("virtual_mtp_device.lifecycle.subprocess.run", autospec=True) as run:
        run.return_value = result
        controller = CommandUsbIpController()

        handle = controller.attach("127.0.0.1", 3241, "1-1")

    assert handle == "12"
    assert run.call_args.args[0] == [
        "usbip", "--tcp-port", "3241", "attach", "-r", "127.0.0.1", "-b", "1-1"
    ]


def test_usbip_controller_detaches_only_the_returned_host_port():
    with patch("virtual_mtp_device.lifecycle.subprocess.run", autospec=True) as run:
        controller = CommandUsbIpController()
        controller.detach("12")

    assert run.call_args.args[0] == ["usbip", "detach", "-p", "12"]
