import os
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from tools import junk_cleanup as jc


@unittest.skipUnless(os.name == "nt", "Windows")
class CleanupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.cache = self.base/"cache"
        self.cache.mkdir()
        self.stop = Event()
        self.plan = [jc.Rule("test",self.cache,days=-1)]*2

    def clean(self):
        return jc.clean(self.base,self.stop,lambda:{self.cache/"active"},plan=self.plan,processes=lambda:{"chrome"})

    def test_delete_and_repeat(self):
        for name in ("gone.tmp","keep.exe","keep.zip","passwords.db","cookies","file.part",
                     "_MEI123/t.tmp","file.parts/assembled","active/test.tmp","downloads/test.tmp","keep.json"):
            path=self.cache/name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"data")
        with (self.cache/"locked.tmp").open("wb") as held:
            result=self.clean()
            self.assertEqual(result[0],1,result[-1].read_text())
            self.assertFalse((self.cache/"gone.tmp").exists())
            self.assertEqual(self.clean()[0],0)
            self.assertEqual(len([p for p in self.cache.rglob("*") if p.is_file()]),11)

    def test_recent_and_process(self):
        path=self.cache/"young.tmp"
        path.touch()
        self.plan=[jc.Rule("young",self.cache),jc.Rule("browser",self.cache,days=-1,processes="chrome")]
        self.assertEqual(self.clean()[0],0)
        self.assertTrue(path.exists())

    def test_mutex_and_cancel(self):
        (self.cache/"file.tmp").touch()
        with jc.exclusive(),self.assertRaises(RuntimeError):
            self.clean()
        self.stop.set()
        self.assertEqual(self.clean()[0],0)

    def test_changed(self):
        path=self.cache/"changed.tmp"
        path.touch()
        real=jc.delete_verified
        def swap(p,info):
            p.write_bytes(b"new")
            real(p,info)
        with patch.object(jc,"delete_verified",swap):
            self.assertEqual(self.clean()[0],0)
        self.assertEqual(path.read_bytes(),b"new")

    def test_hardlink(self):
        path=self.cache/"file.tmp"
        path.touch()
        os.link(path,self.cache/"link.tmp")
        self.assertEqual(self.clean()[0],0)

    def test_rules(self):
        names={rule.name for rule in jc.rules(self.base)}
        self.assertTrue({"User Temp","Gradle","npm","pip","NuGet","Cursor","WER","GH cache"} <= names)

    def test_failed_copy_only(self):
        target=self.cache/"test.exe"
        work=self.cache/"test.exe.parts"
        work.mkdir()
        (work/"state.json").write_text('{"url":"u","total":3,"etag":"e","count":1}')
        (work/"assembled").write_bytes(b"abc")
        (work/"0.part").write_bytes(b"abc")
        failed=lambda: {target}
        with patch.object(jc.time,"time",return_value=jc.time.time()+10*jc.DAY):
            result=jc.clean(self.base,self.stop,lambda:{self.cache},plan=list(jc.obsolete_assemblies(failed)),
                            processes=set,failed=failed)
        self.assertEqual(result[0],1)
        self.assertTrue((work/"state.json").exists())
        self.assertEqual((work/"0.part").read_bytes(),b"abc")

    def test_concurrent_transfer(self):
        from tools.download_engine import download_url
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from concurrent.futures import ThreadPoolExecutor
        ready, resume = Event(), Event()
        payload=b"abc"*100000
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length",str(len(payload)))
                self.end_headers()
                if not self.headers.get("Range"):
                    self.wfile.write(payload[:10000])
                    ready.set()
                    resume.wait(10)
                    self.wfile.write(payload[10000:])
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            dest=self.cache/"new.zip"
            (self.cache/"gone.tmp").touch()
            try:
                with ThreadPoolExecutor(1) as pool:
                    task=pool.submit(download_url,f"http://127.0.0.1:{server.server_port}/test",dest)
                    try:
                        self.assertTrue(ready.wait(5))
                        self.assertEqual(self.clean()[0],1)
                    finally:
                        resume.set()
                    task.result(timeout=10)
                self.assertEqual(dest.read_bytes(),payload)
            finally:
                server.shutdown()


