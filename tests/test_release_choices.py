"""Platform selection, local preferences and GitHub release history."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import device_info as device
from tools import release_choices as releases
from tools.gui_hardware import describe, suggestions
from tools.gui_tasks import catalog_assets


def asset(name, tag="v1.2.3"):
    return dict(name=name, browser_download_url=f"https://github.com/test/app/releases/download/{tag}/{name}",
                digest="sha256:" + "a" * 64, size=1234)


class MetadataTests(unittest.TestCase):
    def test_architecture_and_os(self):
        for name, os_key, arch in [
            ("example-win32-x64-1.2.3.tgz", "windows", "x64"),
            ("example-v1-windows-386-i386.exe", "windows", "x86"),
            ("example-1.0-windows-arm64-portable.zip", "windows", "arm64"),
            ("app-aarch64-apple-darwin.tar.gz", "darwin", "arm64"),
            ("tool-universal2.dmg", "darwin", "universal"),
            ("x86_64-unknown-linux-musl.tar.zst", "linux", "x64"),
            ("app-ARM64-v8a.apk", "android", "arm64"),
            ("app-win32-arm64.zip", "windows", "arm64"),
            ("app-x86_64.rpm", "linux", "x64"),
            ("darwin-amd64.zip", "darwin", "x64"),
            ("app-linux-loongarch64.tgz", "linux", "loong64"),
        ]:
            with self.subTest(name=name):
                row = releases.asset_details(asset(name))
                self.assertEqual((row["platform"], row["architecture"]), (os_key, arch))
                self.assertTrue(row["eligible"])

    def test_recommend_only_unambiguous_compatible_packages(self):
        files = [asset(name) for name in ("app-arm64.exe", "a-x64.dmg", "a-win-x64-debug.zip",
                                           "a-win-x64.exe.zip", "app-win.exe.sha256", "a-win-x64-setup.exe")]
        choose = lambda: releases.recommend(files, platform="windows", architecture="x64")
        self.assertEqual(choose(), (5, "platform_arch"))
        files.append(asset("a-win-x64-portable.zip"))
        self.assertEqual(choose(), (None, "manual"))
        self.assertEqual(releases.recommend(files, platform="windows", architecture="x64", package_type="zip"),
                         (6, "platform_arch"))
        self.assertEqual(releases.recommend(files[:5], platform="windows", architecture="x64"), (None, "manual"))
        self.assertEqual(releases.recommend(files, platform="windows", architecture="x64",
                                            default_url=files[5]["browser_download_url"]), (5, "catalog"))

    def test_ignores_unknown_or_wrong_platform(self):
        files = [asset(n) for n in ("a-linux-x64-arm64.tgz", "windows.apk", "x64.tar.gz",
                                     "app-x64-freebsd.zip", "app-arm64.deb", "linux-win-x64.zip")]
        self.assertEqual(releases.recommend(files, platform="linux", architecture="x64"), (None, "manual"))
        self.assertEqual(releases.recommend([asset("app-x64.dmg"), asset("app-universal.dmg")],
                                            platform="darwin", architecture="arm64"), (1, "platform_arch"))
        intel, other = asset("editor-x64.dmg"), asset("viewer-arm64.dmg")
        self.assertEqual(releases.recommend([intel, other], platform="darwin", architecture="arm64",
                                            default_url=intel["browser_download_url"]), (None, "manual"))

    def test_remember_portable_across_tags_and_forget(self):
        with tempfile.TemporaryDirectory() as root:
            store = releases.AssetPreferences(root)
            key = ("test/App", "windows")
            chosen = asset("A-v1.2.3-windows-x64-portable.zip")
            store.set(*key, chosen, "desktop/v1.2.3", architecture="x64")
            pref = releases.AssetPreferences(root).get("Test/app", "windows", "x64", "desktop/v1.3.0")
            self.assertTrue(pref)
            self.assertIsNone(store.get(*key, "x64", "cli/v1.2.3"))
            self.assertIsNone(store.get("test/app", "linux", "x64"))
            self.assertIsNone(store.get(*key, "arm64"))
            self.assertNotIn("https:", store.path.read_text("utf8"))
            files = [asset(n) for n in ["A-v1.3.0-windows-x64-setup.exe", "A-v1.3.0-windows-x64-portable.zip"]]
            use = lambda rows: releases.recommend(rows, platform="windows", architecture="x64", preference=pref,
                                                   tag="desktop/v1.3.0")
            self.assertEqual(use(files), (1, "preference"))
            self.assertEqual(use(files[:1]), (None, "manual"))
            self.assertEqual(use(files + files), (None, "manual"))
            store.set(*key, architecture="x64", tag="desktop/v1.3.0")
            self.assertIsNone(store.get(*key, "x64", "desktop/v1.3.0"))
            store.path.write_text("{bad json", encoding="utf8")
            self.assertIsNone(store.get(*key))

    def test_explicit_tags_preserve_channel_and_filter_assets(self):
        paths = []
        def fetch(endpoint):
            paths.append(endpoint)
            return {"tag_name":"cli/v1.2.3", "assets":[asset("one.zip"), asset("two.zip")]}
        version, files = releases.get_release("https://github.com/test/app/releases/download/cli/v1.2.3/one.zip",
                                               fetch=fetch)
        self.assertEqual(paths, ["test/app/releases/tags/cli%2Fv1.2.3"])
        self.assertEqual((version, len(files)), ("cli/v1.2.3", 1))
        for tag in ("..", "bad/tag/..", " ../", "cli//a", "cli/v1.2.4"):
            with self.assertRaises(ValueError):
                releases.get_release("test/app", tag, fetch=fetch)

    @patch("tools.repository_download.api")
    def test_catalog_rule_overrides_guess(self, api):
        api.return_value = {"tag_name":"cli/v1.2.3", "assets":[asset("cli-win32-x64.tgz"),
                                                             asset("cli-win32-arm64.tgz")]}
        app = dict(id="cli", repo_path="test/app", pinned_release_tag="cli/v1.2.3",
                   installer_filename_regex=r"cli-win32-x64\.tgz", installer_extensions=[".tgz"])
        version, files, default = catalog_assets(app, "windows")
        api.assert_called_once_with("test/app/releases/tags/cli%2Fv1.2.3")
        self.assertEqual(len(files), 2)
        self.assertEqual(version, "cli/v1.2.3")
        self.assertEqual(default, files[0]["browser_download_url"])

    @patch("tools.repository_download.api")
    def test_replay_stays_in_desktop_or_cli_channel(self, api):
        source = "https://github.com/test/app/releases/download/cli/v2.3.0-build.9/app-cli-win32-x64-2.3.0-build.9.tgz"
        item = asset("app-cli-win32-x64-2.4.0-build.10.tgz", "cli/v2.4.0-build.10")
        api.return_value = [
            dict(tag_name="android/v3.0", assets=[asset("test.apk")]),
            dict(tag_name="cli/v3.0", prerelease=True, assets=[]),
            dict(tag_name="cli/v2.4.0-build.10", assets=[asset("app-cli-win32-arm64-2.4.0-build.10.tgz"), item]),
        ]
        self.assertEqual(releases.latest_matching_asset(source), item)
        api.assert_called_once_with("test/app/releases?per_page=30&page=1")
        api.return_value[-1]["assets"].append(item)
        with self.assertRaises(ValueError):
            releases.latest_matching_asset(source)
        api.return_value = api.return_value[:1]
        with self.assertRaises(ValueError):
            releases.latest_matching_asset(source)

    def test_sparse_page_with_prereleases_and_drafts(self):
        raw = [dict(tag_name="cli/a", draft=True), dict(tag_name="cli/b", prerelease=True),
               dict(tag_name="desktop/c"), dict(tag_name="cli/d")]
        def check(path):
            self.assertEqual(path, "test/app/releases?per_page=4&page=2")
            return raw
        self.assertEqual(releases.release_page("test/app", 2, 4, channel="cli/", fetch=check), ([raw[3]], True))
        self.assertEqual(releases.release_page("test/app", 2, 4, prereleases=True, channel="cli/", fetch=check),
                         ([raw[1], raw[3]], True))
        self.assertEqual(releases.release_page("test/app", 2, 4, channel="unrelated/", fetch=check), ([], True))
        for page, size in ((False, 20), (-1, 20), (0, 20), (1, 101)):
            with self.assertRaises(ValueError):
                releases.release_page("test/app", page, size, fetch=check)


class HardwareTests(unittest.TestCase):
    def test_rtx_families_use_individual_memory_and_supported_os(self):
        info = dict(platform="windows", architecture="x64", gpus=[
            device._gpu(f"NVIDIA GeForce RTX {model}", 8 * 2**30) for model in (5090, 4080, 3080, 2080)])
        hints = device.hardware_targets(info)
        self.assertEqual(hints["software"], ["jesdga95/basalt", "KurrynDev13/Basalt-Ada", "dunkman/Basalt-Ampere"])
        self.assertIn("vram-8gb", hints["models"])
        self.assertNotIn("vram-32gb", hints["models"])
        info["platform"] = "linux"
        self.assertIn("hicaonmb/basalt-turing", device.hardware_targets(info)["software"])

    def test_unified_and_unknown_memory_not_counted_as_dedicated(self):
        info = dict(platform="darwin", architecture="arm64", gpus=[device._gpu("Apple M4", 32*2**30, unified=True),
                                                                    device._gpu("Unknown GPU")])
        hints = device.hardware_targets(info)
        self.assertIn("ml-explore/mlx-lm", hints["software"])
        self.assertFalse(any(s.startswith("vram-") for s in hints["models"]))
        self.assertIsNone(info["gpus"][0]["vram_bytes"])
        info.update(os="macOS", os_version="15", cpu="Apple", logical_cpus=12, memory_bytes=32*2**30,
                    catalog_hints=hints)
        self.assertIn("32.00 GiB", str(describe(info, None)))
        rows = [dict(group="darwin", platform="darwin", app=dict(id="mac", repo_path="ml-explore/mlx-lm")),
                dict(group="custom", platform="darwin", app=dict(id="gpu-fit")),
                dict(group="linux", platform="linux", app=dict(id="gpu-fit"))]
        self.assertEqual(list(suggestions(rows, info)), [("software", rows[0])])

    def test_linux_readers_and_macos_profiler(self):
        def read(path):
            return {"/proc/meminfo":"MemTotal: 8192 kB", "/proc/cpuinfo":"model name : Example CPU"}.get(path, "")
        with patch.object(device, "_read", read), patch.object(device, "_command", return_value="RTX 4090, 24576"):
            cpu, memory, gpus = device._linux()
            self.assertEqual((cpu, memory, gpus[0]["vram_bytes"]), ("Example CPU", 8192*1024, 24*2**30))
        with patch.object(device, "_command", side_effect=["Apple M4", "1234", json.dumps({
            "SPDisplaysDataType":[{"sppci_model":"Apple M4"}, {"_name":"AMD", "spdisplays_vram":"8 GB"}]})]):
            cpu, memory, gpus = device._mac()
            self.assertEqual((cpu, memory), ("Apple M4", 1234))
            self.assertTrue(gpus[0]["unified_memory"])
            self.assertEqual(gpus[1]["vram_bytes"], 8 * 2**30)
