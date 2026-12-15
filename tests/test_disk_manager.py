import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from tools import disk_cleanup as dc


@unittest.skipUnless(os.name == "nt", "Windows only")
class DiskManagerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root/"files"
        self.data.mkdir()
        self.path = self.data/"test.tmp"
        self.path.write_bytes(b"hello")
        self.report = self.root/"history"/"cleanup.log"

    def test_recent(self):
        self.assertFalse(dc.scan_cache("temp",self.data,kind="temp").files)
        self.assertFalse(dc.scan_cache("npm",self.data,kind="dev").files)

    def test_delete(self):
        cache = dc.scan_cache("DirectX",self.data)
        result = dc.clean([cache],self.report)
        self.assertEqual(result[:3],(1,5,0),self.report.read_text("utf8"))
        self.assertFalse(self.path.exists())
        self.assertEqual(dc.history(self.report)[0]["bytes"],5)

    def test_old_temp(self):
        with patch.object(dc.time,"time",return_value=time.time()+9*dc.DAY):
            cache = dc.scan_cache("temp", self.data, kind="temp")
            self.assertEqual(dc.remove(cache)[:2],(1,5))

    def test_protected(self):
        cache = dc.scan_cache("x",self.data)
        self.assertEqual(dc.remove(cache,protected=(self.data,))[0],0)
        self.path.write_bytes(b"changed")
        self.assertEqual(dc.remove(cache)[0],0)
        mei = self.data/"_MEI112233"
        mei.mkdir()
        (mei/"runtime.tmp").touch()
        self.assertEqual(len(dc.scan_cache("cache",self.data).files),1)

    def test_busy(self):
        cache = dc.scan_cache("x",self.data)
        with self.path.open("rb"):
            self.assertEqual(dc.remove(cache)[0],0)

    def test_info(self):
        cache=dc.scan_cache("models",self.data,kind="info")
        self.assertEqual(cache.size,5)
        self.assertFalse(cache.files)
        self.assertEqual(dc.remove(cache)[0],0)

    def test_quick(self):
        items=[dc.Cache(k,self.path,[(self.path,self.path.stat())],kind=k)
               for k in ("logs","dumps","prefetch","restore","hibernate","dev","info")]
        with patch.object(dc,"remove",side_effect=AssertionError):
            dc.clean(items,self.report,quick=True)
        self.assertTrue(self.path.exists())

    def test_usage(self):
        def measure():
            return dc.usage(self.data,0,0,self.root,lambda:None)[0]
        self.assertEqual(measure()[0][2],5)
        self.path.write_bytes(b"changed")
        self.assertEqual(measure()[0][3],2)
        with self.assertRaises(RuntimeError):
            dc.usage(self.data,0,0,self.root,lambda:(_ for _ in ()).throw(RuntimeError()))
        self.assertTrue(self.path.exists())
