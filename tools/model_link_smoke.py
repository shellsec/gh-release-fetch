"""Opt-in packaged UI and public file transfer check, isolated from the user's profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk

import requests

from tools.gui_link_converter import LinkConverter
from tools.gui_tasks import execute


class ProbeQueue:
    def make_task(self, title, kind, source, **kwargs):
        return dict(kind=kind, source=source, threads=2, **kwargs)

    def enqueue(self, tasks):
        self.task, = tasks


def run():
    root = tk.Tk()
    root.withdraw()
    try:
        with TemporaryDirectory() as tmp:
            profile = Path(tmp)
            app = ProbeQueue()
            ui = LinkConverter(root, app, profile)
            base = "https://huggingface.co/Qwen/Qwen3-ASR-0.6B"
            ui.input.set(base)
            ui.convert_now()
            if ui.original.get() != base or ui.result.get():
                return 11
            ui.input.set(base + "/resolve/main/f?token=test")
            ui.convert_now()
            if ui.history.items or ui.result.get():
                return 12
            ui.input.set(base + "/blob/main/config.json")
            ui.convert_now()
            mirror = "https://hf-mirror.com/Qwen/Qwen3-ASR-0.6B/resolve/main/config.json"
            if ui.result.get() != mirror:
                return 13
            row = dict(ui.history.items[0])
            ui.download_link()
            if app.task["source"] != mirror:
                return 14
            ui.route.set("huggingface.co")
            ui.convert_now()
            if ui.result.get() != base + "/resolve/main/config.json":
                return 15
            ui.refill_history(row)
            if ui.result.get() != mirror or ui.route.get() != "hf-mirror.com":
                return 16
            ui.input.set("https://github.com/shellsec/gh-release-fetch")
            ui.route.set("cdn.gh-proxy.com")
            ui.convert_now()
            if not ui.result.get().startswith("https://cdn.gh-proxy.com/"):
                return 17
            app.task["output"] = tmp
            file = execute(app.task, profile, lambda *_: None, lambda: False)
            ref = requests.get(base + "/resolve/main/config.json", timeout=15)
            ref.raise_for_status()
            if Path(file).read_bytes() != ref.content:
                return 18
            return 0
    finally:
        root.destroy()
