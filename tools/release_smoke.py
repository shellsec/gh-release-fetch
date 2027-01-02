"""Opt-in offline exercise of the packaged picker, preferences and duplicate check."""
from hashlib import sha256
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace

from tools.download_checks import FileCheck
from tools.download_engine import download_url
from tools.gui_releases import ReleasePicker
from tools.release_choices import AssetPreferences


def run():
    root = tk.Tk()
    root.withdraw()
    failures = []
    root.report_callback_exception = lambda *args: failures.append(args)
    selected = []
    copied = []
    repo = "example/test"
    try:
        with TemporaryDirectory(prefix="ghrf-picker-") as temp:
            folder = Path(temp)
            app = SimpleNamespace(window=root, events=Queue(), output=tk.StringVar(value=temp),
                                  state_path=folder/"catalog_downloads"/"queue.json",
                                  threads=tk.StringVar(value="4"), copy_link=copied.append)

            def submit(tag, assets, platform):
                selected.append((tag, [a["name"] for a in assets], platform))
                return True

            def files(tag):
                return [dict(name=f"tool-{tag}-windows-x64-{kind}", size=5*1024**2,
                             browser_download_url=f"https://github.com/{repo}/releases/download/{tag}/{kind}")
                        for kind in ("setup.exe", "portable.zip")]

            ui = ReleasePicker(app, repo, submit, platform="windows")
            ui.show_assets("v2.0", files("v2.0"))
            root.update()
            if ui.listing.selection():
                return 11
            ui.listing.selection_set("1")
            root.update()
            ui.save.invoke()
            ui.commit.invoke()
            if len(selected) != 1 or not AssetPreferences(folder).get(repo, "windows"):
                return 12
            ui = ReleasePicker(app, repo, submit, platform="windows")
            ui.request = lambda _op, callback: callback(([dict(tag_name="v1.0", assets=files("v1.0"))], False))
            ui.toggle.invoke()
            ui.versions.selection_set("0")
            ui.pick.invoke()
            root.update()
            if ui.listing.selection() != ("1",) or len(selected) != 1:
                return 13
            ui.copy.invoke()
            if copied != [files("v1.0")[1]["browser_download_url"]]:
                return 14
            ui.forget.invoke()
            ui.listing.selection_set(("0", "1"))
            root.update()
            if not ui.save.instate(("disabled",)):
                return 15
            ui.commit.invoke()
            if selected[-1] != ("v1.0", [a["name"] for a in files("v1.0")], "windows"):
                return 16
            guard = FileCheck(folder)
            guard.requested = folder/"test.bin"
            payload = b"verified file"
            guard.requested.write_bytes(payload)

            def offline(*args, **kwargs):
                raise AssertionError("Unexpected network request")

            found = download_url("https://example.org/test.bin", folder/"new.bin",
                                 guard=guard, digest=sha256(payload).hexdigest(), request=offline, report=lambda _: None)
            if found != guard.requested or failures:
                return 17
            return 0
    finally:
        root.destroy()
