from contextlib import nullcontext
import hashlib
from pathlib import Path
from queue import Queue
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tools import download_checks as checks
from tools import download_engine as engine
from tools import gui_tasks, repository_download as repository

DATA = b"01234567" * 128
URL = "https://example.org/test.bin"
SHA = hashlib.sha256(DATA).hexdigest()


class Transfer:
    def __init__(self, payload=DATA, etag='"v1"', ranged=True, known=True):
        self.payload, self.etag, self.ranged, self.known = payload, etag, ranged, known
        self.calls = []

    def __call__(self, url, headers, **_):
        part = headers.get("Range") if self.ranged else None
        self.calls.append(part)
        data = self.payload
        response_headers = {"ETag": self.etag}
        if part:
            start, end = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", part).groups())
            response_headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
            data = data[start:end+1]
        if self.known:
            response_headers["Content-Length"] = str(len(data))
        return nullcontext(SimpleNamespace(status_code=206 if part else 200, headers=response_headers,
                                           raise_for_status=lambda: None, iter_content=lambda _: [data]))


class PlanningTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "test.bin"
        self.state = self.root / "test.bin.parts"
        self.task = dict(kind="direct", threads=1, source=URL, output=str(self.root))
        self.events = []

    def execute(self, request, **overrides):
        with patch.object(engine.requests, "get", request):
            return gui_tasks.execute(dict(self.task, **overrides), self.root, lambda _: None, lambda: False,
                                     on_status=lambda *args: self.events.append(args))

    def test_official_digest_reuses_bytes_without_network(self):
        self.file.write_bytes(DATA)
        request = Transfer()
        found = self.execute(request, digest="sha256:" + SHA, asset_size=len(DATA))
        self.assertEqual(found, self.file)
        self.assertEqual(request.calls, [])
        self.assertIn(("reused", "sha256", len(DATA)), self.events)
        self.assertFalse(self.state.exists())

    def test_modified_same_size_is_not_reused_and_numbered_copy_is_found(self):
        self.file.write_bytes(DATA[::-1])
        request = Transfer()
        found = self.execute(request, digest=SHA)
        self.assertEqual(found.name, "test (2).bin")
        self.assertEqual(self.file.read_bytes(), DATA[::-1])
        self.assertEqual(found.read_bytes(), DATA)
        request.calls.clear()
        self.assertEqual(self.execute(request, digest=SHA), found)
        self.assertEqual(request.calls, [])
        self.assertEqual(self.execute(request, digest=SHA, force_download=True).name, "test (3).bin")
        self.assertEqual(self.file.read_bytes(), DATA[::-1])

    def test_fresh_strong_etag_requires_receipt_and_rehash(self):
        request = Transfer()
        found = self.execute(request)
        self.assertEqual(found, self.file)
        index = (self.root / "catalog_downloads" / "file-checks.json").read_text("utf8")
        self.assertNotIn(URL, index)
        self.assertNotIn(str(self.root), index)
        request.calls.clear()
        self.assertEqual(self.execute(request), self.file)
        self.assertEqual(request.calls, ["bytes=0-0"])
        self.assertIn(("reused", "etag_sha256", len(DATA)), self.events)
        self.file.write_bytes(DATA[::-1])
        self.assertNotEqual(self.execute(request), self.file)
        self.assertEqual(self.file.read_bytes(), DATA[::-1])

    def test_changed_url_or_validator_and_weak_etags_do_not_reuse(self):
        self.execute(Transfer())
        self.assertNotEqual(self.execute(Transfer(), source=URL+"?download=1"), self.file)
        self.assertNotEqual(self.execute(Transfer(etag='"v2"')), self.file)
        self.assertNotEqual(self.execute(Transfer(etag='W/"v2"')), self.file)
        self.assertFalse(any(e[0] == "reused" for e in self.events))

    def test_hash_verification_respects_pause_and_cannot_traverse_from_receipts(self):
        guard = checks.FileCheck(self.root)
        guard.requested = self.file
        self.file.write_bytes(DATA)
        with self.assertRaises(engine.DownloadPaused):
            guard.existing(SHA, lambda: engine.check_pause(lambda: True))
        self.assertEqual(list(guard.candidates({"name": "../test (2).bin"})), [self.file])
        self.assertEqual(list(guard.candidates({"name": "unrelated.bin"})), [self.file])

    def test_destination_guard_while_finishing(self):
        guard = checks.FileCheck(self.root)
        guard.requested = self.file
        with self.assertRaises(FileExistsError):
            engine.download_url(URL, self.file, threads=1, guard=guard, request=Transfer(), report=lambda _:None,
                                validator=lambda _:self.file.write_bytes(b"someone else's file"))
        self.assertEqual(self.file.read_bytes(), b"someone else's file")

    def test_space_math_and_nonexistent_directory(self):
        self.assertGreater(checks.disk_free(self.root / "missing" / "subdir"), 0)
        with patch.object(checks, "disk_free", return_value=120):
            plan = checks.space_plan(self.root, 100, threads=2, resumed=80, parallel_threshold=1)
            self.assertEqual(plan["required_bytes"], 120)
            self.assertEqual(plan["assembly_bytes"], 100)
            self.assertTrue(plan["sufficient"])
            self.assertEqual(checks.space_plan(self.root, 100, threads=1, resumed=40)["required_bytes"], 60)
            self.assertIsNone(checks.space_plan(self.root, None)["sufficient"])
            for bad in (-1, "100", 2.5, True):
                with self.assertRaises(ValueError):
                    checks.space_plan(self.root, bad)

    def test_serial_batch_peak_is_not_double_the_total(self):
        mib = 2**20
        self.assertEqual(checks.queue_peak([12*mib, 4*mib], 4), 24*mib)
        self.assertEqual(checks.queue_peak([4*mib, 12*mib], 4), 28*mib)
        self.assertEqual(checks.queue_peak([4*mib, 12*mib], 1), 16*mib)
        self.assertIsNone(checks.queue_peak([None, 123], 4))

    def test_low_space_before_writing_and_valid_partial_can_resume(self):
        request = Transfer()
        with patch.object(checks, "disk_free", return_value=len(DATA)-1), self.assertRaises(checks.InsufficientSpace) as ctx:
            self.execute(request)
        self.assertEqual(request.calls, ["bytes=0-0"])
        self.assertFalse(self.state.exists())
        self.assertEqual(engine.failure_details(ctx.exception)["reason"], "space")
        self.state.mkdir()
        engine.atomic_json(self.state / "state.json", dict(url=URL, etag=request.etag, total=len(DATA), count=1))
        (self.state / "0.part").write_bytes(DATA[:64])
        with patch.object(checks, "disk_free", return_value=len(DATA)-64):
            result = self.execute(request, reserved_target=str(self.file))
        self.assertEqual(result.read_bytes(), DATA)
        self.assertIn("bytes=64-1023", request.calls)
        self.assertIn(("resume", 64), self.events)

    def test_parallel_assembly_and_cancellation_keep_only_parts(self):
        stop = []
        def on_status(stage, *_):
            if stage == "verify":
                stop.append(True)
        with self.assertRaises(engine.DownloadPaused):
            engine.download_url(URL, self.file, threads=2, min_parallel_size=32, request=Transfer(),
                                on_status=on_status, cancelled=lambda: bool(stop), report=lambda _: None)
        self.assertFalse((self.state / "assembled").exists())
        self.assertEqual(sum(p.stat().st_size for p in self.state.glob("*.part")), len(DATA))
        with patch.object(checks, "disk_free", return_value=len(DATA)):
            result = engine.download_url(URL, self.file, threads=2, min_parallel_size=32, request=Transfer(),
                                         digest=SHA, report=lambda _: None)
        self.assertEqual(result.read_bytes(), DATA)

    def test_unknown_size_and_model_validation(self):
        with patch.object(checks, "disk_free", side_effect=[1024, 0]), self.assertRaises(checks.InsufficientSpace):
            self.execute(Transfer(ranged=False, known=False))
        self.assertFalse(self.file.exists())
        with self.assertRaises(ValueError):
            self.execute(Transfer(), model_size=len(DATA) + 1)
        self.assertFalse(self.file.exists())

    def test_zip_checks_expanded_size_before_creating_directory(self):
        file = self.root / "archive.zip"
        with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("folder/file.bin", DATA)
        with patch.object(checks, "disk_free", return_value=100), self.assertRaises(checks.InsufficientSpace):
            repository.extract_zip(file)
        self.assertFalse(file.with_suffix("").exists())
        self.assertTrue(file.is_file())

    def test_zip_retry_reuses_verified_archive_but_preserves_extracted_files(self):
        file = self.root / "archive.zip"
        with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("content.bin", DATA)
        packed = file.read_bytes()
        request = Transfer(packed)
        options = dict(source="https://example.org/archive.zip", extract=True,
                       digest=hashlib.sha256(packed).hexdigest(), reserved_target=str(file))
        with patch.object(checks, "disk_free", return_value=100), self.assertRaises(checks.InsufficientSpace):
            self.execute(request, **options)
        self.assertEqual(self.execute(request, **options), self.root / "archive")
        self.assertEqual(request.calls, [])
        user_file = self.root / "archive" / "content.bin"
        user_file.write_bytes(b"changed")
        self.assertEqual(self.execute(request, **options), self.root / "archive (2)")
        self.assertEqual(user_file.read_bytes(), b"changed")
        self.assertEqual((self.root / "archive (2)" / "content.bin").read_bytes(), DATA)

    def test_replay_uses_resolved_filename_size_and_digest(self):
        old = "https://github.com/t/app/releases/download/desktop/v1.0.0/t-1.0.0.exe"
        url = "https://github.com/t/app/releases/download/desktop/v1.1.0/t-1.1.0.exe"
        asset = dict(name="t-1.1.0.exe", browser_download_url=url, size=len(DATA), digest="sha256:" + SHA)
        expected = self.root / "repository" / asset["name"]
        expected.parent.mkdir()
        expected.write_bytes(DATA)
        recorded = []
        task = dict(self.task, kind="release-latest", source=old, digest="bad", asset_size=1)
        with patch.object(gui_tasks, "latest_matching_asset", return_value=asset), \
                patch.object(engine, "ranked_routes", side_effect=AssertionError("unnecessary transfer")):
            result = gui_tasks.execute(task, self.root, lambda _: None, lambda: False, resolved=recorded.append)
        self.assertEqual(result, expected)
        self.assertEqual(recorded, [url])
        self.assertEqual(task["source"], old)

    def test_desktop_worker_pauses_instead_of_failing(self):
        from windows_gui import App
        item = dict(self.task)
        fake = SimpleNamespace(events=Queue(), stop=SimpleNamespace(is_set=lambda: False))
        with patch("windows_gui.execute", side_effect=checks.InsufficientSpace(dict(required_bytes=1234,free_bytes=1))):
            App.worker(fake, item)
        self.assertEqual(fake.events.get_nowait()[2], ("error", {"reason":"space"}))
        self.assertEqual(fake.events.get_nowait()[2][0], "paused")
