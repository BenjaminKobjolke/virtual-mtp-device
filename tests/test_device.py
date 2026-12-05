"""Drive the virtual device through usbip-python's in-process host: no driver needed."""

from usbip.classes.host.mtp import MtpHost
from usbip.transport import Loopback

from virtual_mtp_device import build_device


def children(host, parent):
    return {host.object_info(h)["name"]: h for h in host.object_handles(parent=parent)}


def test_browse_read_and_write(tmp_path):
    (tmp_path / "Music").mkdir()
    (tmp_path / "Music" / "song.mp3").write_bytes(b"abc")
    (tmp_path / "Grüße.txt").write_bytes(b"hello")
    (tmp_path / "Empty").mkdir()

    loop = Loopback()
    build_device(tmp_path).plug(via=loop)
    with MtpHost.open(transport=loop) as host:
        host.open_session()
        assert len(host.storage_ids()) == 1

        root = children(host, 0xFFFFFFFF)
        assert set(root) == {"Music", "Grüße.txt", "Empty"}
        assert host.get_object(root["Grüße.txt"]) == b"hello"
        assert children(host, root["Empty"]) == {}

        music = children(host, root["Music"])
        assert host.get_object(music["song.mp3"]) == b"abc"

        host.create_file(root["Music"], "new.txt", b"uploaded")
        assert (tmp_path / "Music" / "new.txt").read_bytes() == b"uploaded"
