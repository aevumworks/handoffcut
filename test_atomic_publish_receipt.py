import contextlib
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from atomic_publish_receipt import publish_once


def sha(x):return hashlib.sha256(x).hexdigest()


@contextlib.contextmanager
def held_reader(path):
    if os.name!="nt":
        with path.open("rb") as f:
            yield f
        return
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,
                    wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    close=kernel.CloseHandle
    close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    # GENERIC_READ, share read/write but intentionally not FILE_SHARE_DELETE.
    handle=create(str(path),0x80000000,3,None,3,0x80,None)
    if handle==ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:yield None
    finally:close(handle)


class AtomicPublishTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.dest=root/"manifest.json";self.stage=root/"staged.json"
        self.old=b'{"revision":1}';self.new=b'{"revision":2}'
        self.dest.write_bytes(self.old);self.stage.write_bytes(self.new)

    def publish(self):
        return publish_once(self.stage,self.dest,sha(self.old),sha(self.new))

    def test_native_reader_and_explicit_recovery(self):
        with held_reader(self.dest) as held:
            receipt=self.publish()
            if os.name=="nt":
                self.assertEqual(receipt["status"],"blocked_preserved")
                self.assertTrue(receipt["old_intact"] and receipt["staged_intact"])
                self.assertEqual(self.dest.read_bytes(),self.old)
                self.assertEqual(self.stage.read_bytes(),self.new)
            else:
                self.assertEqual(receipt["status"],"published")
                self.assertEqual(held.read(),self.old)
                self.assertEqual(self.dest.read_bytes(),self.new)
            self.assertFalse(receipt["retry_authorized"])
        if os.name=="nt":
            result=self.publish()
            self.assertEqual(result["status"],"published")
        self.assertFalse(self.stage.exists())
        self.assertEqual(self.dest.read_bytes(),self.new)
        print("Native held-reader replace",os.name,receipt["status"],"new revision observed")

    def test_injected_denial_no_unlink_or_retry(self):
        with patch("atomic_publish_receipt.os.replace",side_effect=PermissionError("fictional")) as replace:
            r=self.publish()
            replace.assert_called_once()
        self.assertEqual(r["status"],"blocked_preserved")
        self.assertFalse(r["retry_authorized"])
        self.assertEqual(self.stage.read_bytes(),self.new)
        self.assertEqual(self.dest.read_bytes(),self.old)

    def test_wrong_old_pin_never_replaces(self):
        self.dest.write_bytes(b"newer revision")
        with patch("atomic_publish_receipt.os.replace") as replace:
            with self.assertRaises(ValueError):self.publish()
            replace.assert_not_called()
        self.assertEqual(self.dest.read_bytes(),b"newer revision")
        self.assertEqual(self.stage.read_bytes(),self.new)
