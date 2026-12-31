"""Manual Windows cleanup. Only the Tk thread touches widgets."""
import os
import sys
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from tkinter import ttk, messagebox

from tools import junk_cleanup
from tools.gui_language import tr


class DiskCleanup:
    def __init__(self, app, settings, profile):
        self.app = app
        self.window = app.window
        self.profile = profile
        self.busy = False
        self.button = ttk.Button(settings, text=tr("一键垃圾清理"), command=self.quick)
        self.button.pack(side="left", padx=(6, 0))
        self.outputs = set()
        app.output.trace_add("write", self.track_output)
        self.track_output()

    def track_output(self, *_):
        value = self.app.output.get().strip()
        if value:
            self.outputs = self.outputs | {Path(os.path.abspath(os.path.expanduser(value)))}

    def guards(self):
        roots = set(self.outputs)
        roots.add(Path(sys.executable))
        if hasattr(sys, "_MEIPASS"):
            roots.add(Path(sys._MEIPASS))
        for task in [self.app.active or {}, *self.app.tasks]:
            for key in ("output", "target", "result", "reserved_target"):
                value = task.get(key)
                if isinstance(value, str) and value and Path(value).is_absolute():
                    roots.add(Path(value))
        return roots

    def failed(self):
        tasks = list(self.app.tasks)
        return {Path(t["reserved_target"]) for t in tasks if t.get("state") == "failed"
                and t.get("kind") != "git" and t.get("reserved_target") and Path(t["reserved_target"]).is_absolute()
                and not any(o is not t and o.get("reserved_target") == t["reserved_target"] for o in tasks)}

    def quick(self):
        if self.busy:
            self.stop.set()
            self.button.configure(state="disabled", text=tr("正在取消…"))
            return
        self.busy = True
        self.stop = Event()
        self.button.configure(text=tr("取消清理"))
        queue = Queue()
        self.paths = self.guards()

        def worker():
            try:
                queue.put(junk_cleanup.clean(self.profile, self.stop, lambda: self.paths, failed=self.failed))
            except Exception as exc:
                queue.put(exc)

        def poll():
            self.paths = self.guards()
            try:
                result = queue.get_nowait()
            except Empty:
                self.window.after(100, poll)
                return
            self.busy = False
            self.button.configure(state="normal", text=tr("一键垃圾清理"))
            if self.app.closing:
                return
            if isinstance(result, Exception):
                messagebox.showerror(tr("一键垃圾清理"), str(result), parent=self.window)
                return
            count, skipped, change, free, elapsed, report = result
            title = tr("清理已取消") if self.stop.is_set() else tr("垃圾清理完成")
            summary = tr("C 盘净可用空间变化：{:+,.2f} MiB\n已删除文件：{:,}\n已跳过项目：{:,}\n清理耗时：{:.1f} 秒\nC 盘剩余空间：{:.2f} GiB").format(
                change/2**20, count, skipped, elapsed, free/2**30)
            if messagebox.askyesno(title, summary+"\n\n"+tr("查看清理日志？"), parent=self.window):
                try:
                    os.startfile(str(report))
                except OSError as exc:
                    messagebox.showerror(title, str(exc), parent=self.window)

        Thread(target=worker, daemon=True).start()
        self.window.after(100, poll)
