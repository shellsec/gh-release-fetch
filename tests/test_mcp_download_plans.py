import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.gui_mcp import DesktopMCP, TOOLS
from tools.local_mcp import dispatch
from tools.release_choices import AssetPreferences


REPO = "sample/tool"
ROOT = f"https://github.com/{REPO}/releases/download/"
CONTENT = b"a small fixture"
SHA = hashlib.sha256(CONTENT).hexdigest()


def release(tag):
    return dict(tag_name=tag, html_url=f"https://github.com/{REPO}/releases/tag/{tag}", assets=[
        dict(name=name, size=len(CONTENT), browser_download_url=ROOT+tag+"/"+name, digest="sha256:"+SHA)
        for name in [f"app-{tag}-win-x64-setup.exe", f"app-{tag}-win-x64-portable.zip",
                     f"app-{tag}-linux-arm64.tgz", "sha256.txt"]])


class ClientTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.base = Path(td.name)
        self.app = SimpleNamespace(output=SimpleNamespace(get=lambda:str(self.base)), tasks=[],
                                   threads=SimpleNamespace(get=lambda:"4"))
        def make(title, kind, url, **kwargs):
            return dict(title=title, kind=kind, source=url, id=str(len(self.app.tasks)), state="waiting",
                        message="", output=str(self.base), **kwargs)
        def enqueue(tasks):
            self.app.tasks.extend(tasks)
            return tasks
        self.app.make_task = make
        self.app.enqueue = enqueue
        self.server = DesktopMCP(self.app, self.base)
        self.server._gui = self.server.on_gui
        self.calls = []
        def fake_api(path):
            self.calls.append(path)
            if "/releases?" in path:
                return [dict(release("beta"), prerelease=True), release("v1"), release("v0")]
            if path.endswith("/latest"):
                return release("v1")
            return release(path.split("tags/")[1])
        api = patch("tools.gui_mcp.api", fake_api)
        api.start()
        self.addCleanup(api.stop)

    def call(self, name, **args):
        req = dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=name,arguments=args))
        result = dispatch(req, TOOLS, self.server.invoke, "https://example.org")["result"]
        self.assertFalse(result.get("isError"), result)
        return json.loads(result["content"][0]["text"])

    def test_read_only_tools_and_no_queue_side_effects(self):
        self.server.config["downloads"] = False
        for tool in ("hardware_info", "release_assets", "release_versions", "download_space", "download_exists"):
            self.assertTrue(TOOLS[tool]["annotations"]["readOnlyHint"])
        with patch("tools.gui_mcp.hardware_info", return_value={"architecture":"arm64"}):
            info = self.call("hardware_info")
            self.assertIn("free_bytes", info)
            self.assertNotIn(str(self.base), str(info))
        data = self.call("release_versions", repository=REPO, page_size=3)
        self.assertEqual([v["tag"] for v in data["items"]], ["v1", "v0"])
        self.assertTrue(data["has_more"])
        self.assertEqual(self.call("release_assets",repository=REPO,tag="v0")["version"],"v0")
        self.assertEqual(self.call("download_space",size_bytes=5*2**20)["assembly_bytes"],5*2**20)
        self.assertFalse(self.app.tasks)
        calls = len(self.calls)
        with self.assertRaises(ValueError):
            self.server.invoke("download",dict(repository=REPO, tag="v1",asset_name="sha256.txt"))
        self.assertEqual(len(self.calls),calls)
        self.assertFalse(self.app.tasks)

    def test_explicit_version_and_preference_only_after_enqueue(self):
        waiting = self.call("download", repository=REPO, tag="v0", platform="windows", remember_preference=True)
        self.assertEqual(waiting["state"], "select_attachment")
        self.assertFalse(self.app.tasks)
        self.assertFalse(AssetPreferences(self.base).path.exists())
        name = "app-v0-win-x64-portable.zip"
        options = dict(repository=REPO, tag="v0", platform="windows", architecture="x64")
        result = self.call("download", **options, asset_name=name, remember_preference=True,force_download=True)
        self.assertTrue(result[0]["preference_saved"])
        item = self.app.tasks[0]
        self.assertTrue(item["force_download"])
        self.assertEqual(item["source"], ROOT+"v0/"+name)
        self.assertEqual(item["digest"], SHA)
        self.assertEqual(item["asset_size"],len(CONTENT))
        self.assertEqual(Path(item["output"]),self.base/"windows")
        result = self.call("release_assets",repository=REPO,platform="windows",architecture="x64")
        self.assertEqual(result["recommended"], "app-v1-win-x64-portable.zip")
        self.assertEqual(result["reason"],"preference")
        self.assertEqual(self.call("download_status",task_id=item["id"])["state"],"waiting")
        # A recommendation must not silently enqueue a file.
        self.assertEqual(self.call("download",repository=REPO)["state"],"select_attachment")
        self.assertEqual(len(self.app.tasks),1)

    def test_match_all_criteria_or_choose_exact_name(self):
        picked = self.call("download",repository=REPO,platform="windows",architecture="x64",package_type="exe")
        self.assertEqual(picked[0]["state"],"waiting")
        self.assertIn("setup.exe",self.app.tasks[0]["source"])
        bad = self.call("download",repository=REPO,platform="windows",asset_name="app-v1-linux-arm64.tgz")
        self.assertEqual(bad["state"],"select_attachment")
        self.assertEqual(self.call("download",repository=REPO,platform="windows",asset_name="sha256.txt")[0]["state"],
                         "waiting")
        self.assertEqual(len(self.app.tasks),2)

    def test_existence_is_not_just_a_filename_check(self):
        url = ROOT+"v0/sha256.txt"
        check = lambda: self.call("download_exists",url=url, platform="windows")
        path = self.base / "windows" / "sha256.txt"
        self.assertEqual(check()["state"],"missing")
        path.with_name("sha256.txt.parts").mkdir(parents=True)
        self.assertEqual(check()["state"],"partial")
        path.write_bytes(CONTENT[::-1])
        self.assertEqual(check()["state"],"same_name")
        path.write_bytes(CONTENT)
        self.assertEqual(check()["state"],"verified")
        self.assertEqual(check()["space"]["required_bytes"],0)
        self.assertEqual(self.call("download_space",url=url,platform="windows",force_download=True)["space"]["required_bytes"],
                         len(CONTENT))
        self.assertFalse(self.app.tasks)
        self.assertEqual(path.read_bytes(),CONTENT)

    def test_sensitive_links_and_untrusted_input_are_rejected_before_network(self):
        for tool, args in [
            ("release_versions",dict(repository="https://github.com/a/b?token=secret")),
            ("release_assets",dict(repository=REPO,tag="a/../b")),
            ("download_exists",dict(platform="../",url=ROOT+"v1/sha256.txt")),
            ("download_exists",dict(url="https://example.org/x?key=secret")),
            ("download_exists",dict(url="file:///secret")),
            ("download_space",dict(size_bytes=True)),
            ("download",dict(repository=REPO,force_download="no")),
            ("download",dict(repository=REPO,urls=["https://example.org/a"])),
            ("download",dict(urls=["https://example.org/a"],tag="v0")),
        ]:
            with self.subTest(tool=tool, args=args), self.assertRaises(ValueError) as caught:
                self.server.invoke(tool,args)
            self.assertNotIn("secret",str(caught.exception))
        self.assertFalse(self.calls)
        self.assertFalse(self.app.tasks)
