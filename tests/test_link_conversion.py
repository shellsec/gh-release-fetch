import json
import queue
import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools.gui_link_converter import LinkConverter
from tools.gui_link_picker import LinkPicker
from tools.gui_mcp import DesktopMCP, TOOLS
from tools.gui_tasks import extract_links
from tools.link_batch import convert_batch
from tools.link_formats import github_file, model_file
from tools.local_mcp import dispatch

GH = "https://github.com/o/r/blob/main/sub/a%20b.py"
RAW = "https://raw.githubusercontent.com/o/r/main/sub/a%20b.py"
HF = "https://huggingface.co/org/name"
MS = "https://www.modelscope.cn/models/org/name"
FILE = "/blob/main/sub/model-Q4_K_M.gguf"
META = dict(sha="abc", siblings=[
    dict(rfilename="sub/model-Q4_K_M.gguf", size=7, lfs=dict(sha256="a"*64)),
    dict(rfilename="sub/a.json", size=10), dict(rfilename="README.md", size=2),
    dict(rfilename="../unsafe"), dict(rfilename="sub/evil%2fpath")])


class ConversionTests(unittest.TestCase):
    def setUp(self):
        self.mcp = object.__new__(DesktopMCP)
        self.mcp.config = dict(downloads=True)

    def test_views_and_extraction(self):
        text = f"文章 [{GH}]({GH}#L1-L5)，{RAW}。{MS}、{HF}，github.com/o/r"
        self.assertEqual(extract_links(GH), ["https://github.com/o/r"])
        self.assertEqual(self.mcp.invoke("extract_links", dict(text=text)),
                         [GH+"#L1-L5", MS, HF, "https://github.com/o/r"])
        self.assertEqual(github_file(GH+"?raw=true#L1"), RAW)
        self.assertEqual(github_file("https://github.com/o/r/tree/main"), "https://github.com/o/r/tree/main")

    def test_batch(self):
        choose = Mock(return_value=("direct", RAW))
        result = convert_batch(dict(text=f"{GH} {RAW} {GH}2 {HF} {MS} {HF+FILE} {MS+FILE}"), choose)
        self.assertEqual(result["duplicates"], 1)
        self.assertEqual([r["kind"] for r in result["items"]],
                         ["file", "file", "model_repo", "model_repo", "model_file", "model_file"])
        self.assertEqual(result["items"][-1]["route"], "direct")
        self.assertIn("hf-mirror.com", result["items"][-2]["url"])
        choose.assert_called_once_with(RAW)
        with self.assertRaises(ValueError):
            convert_batch(dict(text=" ".join(GH+str(i) for i in range(101))), choose)

    def test_skip_unsafe_before_routing(self):
        choose = Mock()
        urls = [GH+"?token=secret", MS+FILE+"?signature=secret", HF+FILE+"#secret",
                "https://unknown.example/o/r", "https://user:secret@github.com/o/r",
                HF+"/blob/main/%252e%252e/x", GH+"/../../foo",
                "https://huggingface.co.evil.test/o/r", "https://github.com/o/r?secret=123"]
        result = convert_batch(dict(urls=urls), choose)
        self.assertFalse(result["items"])
        self.assertEqual(result["skipped"], len(urls))
        self.assertNotIn("secret", str(result))
        choose.assert_not_called()

    @patch("tools.mcp_models.metadata", return_value=META)
    def test_folder_and_gated(self, meta):
        args = dict(url=HF+"/tree/test/sub", page_size=1)
        result = self.mcp.invoke("model_files", args)
        self.assertTrue(result["has_more"])
        self.assertEqual(result["total"], 2)
        self.assertIn("/revision/test", meta.call_args.args[0])
        result = self.mcp.invoke("model_files", dict(args, filter="gguf"))
        self.assertEqual(result["items"][0]["quantization"], "Q4_K_M")
        meta.return_value = dict(gated=True)
        with self.assertRaises(ValueError):
            self.mcp.invoke("model_files", args)

    @patch("tools.mcp_models.metadata", return_value=dict(Files=[dict(Type="blob", Path="sub/file x", Size=15)]))
    def test_modelscope(self, meta):
        result = self.mcp.invoke("model_files", dict(url=MS+"/files?version=release-1"))
        url = "https://modelscope.cn/models/org/name/resolve/release-1/sub/file%20x"
        self.assertEqual(result["items"][0]["url"], url)
        self.assertEqual(meta.call_args.kwargs["params"]["Revision"], "release-1")
        blob = MS+"/blob/release-1/sub/file%20x"
        self.assertEqual(model_file(blob), url)
        self.assertEqual(self.mcp.invoke("convert_link", dict(url=blob))["url"], url)
        self.assertEqual(self.mcp.invoke("convert_link", dict(url=MS))["next_tool"], "model_files")

    @patch("tools.gui_mcp.choose_route", return_value=("direct", RAW))
    def test_rpc_and_queue(self, choose):
        req = dict(id=1, jsonrpc="2.0", method="tools/call",
                   params=dict(name="convert_links", arguments=dict(urls=[GH, RAW, HF])))
        reply = dispatch(req, TOOLS, self.mcp.invoke, "")
        rows = json.loads(reply["result"]["content"][0]["text"])["items"]
        self.assertEqual(len(rows), 2)
        self.assertIsNone(rows[1]["url"])
        self.mcp._gui = Mock(return_value=[])
        self.mcp.invoke("download", dict(urls=[GH+"#L1", RAW]))
        self.assertEqual(self.mcp._gui.call_args.args[1]["urls"], [RAW])
        self.mcp.config["downloads"] = False
        with self.assertRaises(ValueError):
            self.mcp.invoke("download", dict(urls=[GH]))


class PickerTests(unittest.TestCase):
    @patch("tools.mcp_models.metadata", return_value=META)
    def test_selection_and_submission(self, _):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display unavailable")
        root.withdraw()
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as folder:
            app = SimpleNamespace(events=queue.Queue(), enqueue=Mock(),
                                  make_task=lambda title, kind, url, **kw: dict(url=url, **kw))
            ui = LinkConverter(root, app, Path(folder))
            ui.input.set(HF)
            ui.convert_now()
            self.assertTrue(ui.files_button.instate(["!disabled"]))
            picker = ui.pick_files()
            _, callback, value = app.events.get(timeout=5)
            callback(value)
            picker.query.set("sub/")
            picker.select_all()
            self.assertEqual(len(picker.selected()), 2)
            picker.mirror.set(False)
            picker.update_routes()
            app.enqueue.assert_not_called()
            picker.download()
            tasks = app.enqueue.call_args.args[0]
            self.assertEqual(len(tasks), 2)
            self.assertTrue(all(t["url"].startswith(HF+"/resolve/abc/") for t in tasks))
            self.assertEqual(tasks[1]["digest"], "a"*64)
            self.assertEqual(tasks[1]["model_size"], 7)
            ui.input.set(GH)
            ui.route.set(ui.direct)
            ui.convert_now()
            self.assertEqual(ui.result.get(), RAW)
            ui.input.set(MS+FILE)
            ui.convert_now()
            self.assertEqual(ui.route.get(), "modelscope.cn")
            self.assertEqual(ui.result.get(), model_file(MS+FILE))
            ui.input.set(GH)
            ui.route.set(ui.direct)
            ui.convert_now()
            batch = LinkPicker(ui, ui, text=f"{GH} {RAW} {HF}")
            _, callback, value = app.events.get(timeout=5)
            callback(value)
            batch.select_all()
            batch.download()
            self.assertEqual(len(app.enqueue.call_args.args[0]), 1)
            self.assertEqual(app.enqueue.call_args.args[0][0]["url"], RAW)
            batch.text.insert("end", " changed")
            batch.download()
            self.assertEqual(app.enqueue.call_count, 2)
