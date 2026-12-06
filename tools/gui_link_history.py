"""Local, independently managed histories for the link tools."""

from datetime import datetime
import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.parse import urlsplit

from tools.download_engine import atomic_json
from tools.gui_language import tr


def recordable_url(value):
    if not isinstance(value, str) or not value:
        return False
    if any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        return False
    try:
        url = urlsplit(value)
        return (url.scheme in {"http", "https"} and bool(url.hostname)
                and url.username is None and (url.port is None or 0 < url.port <= 65535))
    except ValueError:
        return False


class LinkHistory:
    def __init__(self, profile, filename, title, *, decoded_text=False):
        self.path = Path(profile) / "link_history" / filename
        self.title = title
        self.decoded_text = decoded_text
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        self.enabled = data.get("enabled") is not False
        rows = data.get("items")
        self.items = [row for row in rows if isinstance(row, dict)
                      and self.accepts(row.get("url"), row.get("result"))
                      and isinstance(row.get("time"), str)
                      and isinstance(row.get("route", ""), str)][:50] if isinstance(rows, list) else []
        self.window = None
        self.refresh = None

    def accepts(self, value, result=None):
        if self.decoded_text:
            return isinstance(value, str) and bool(value)
        return recordable_url(value) and (result is None or recordable_url(result))

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(self.path, {"enabled": self.enabled, "items": self.items})
        except OSError:
            return False
        return True

    def record(self, url, **fields):
        if not self.enabled or not self.accepts(url, fields.get("result")):
            return "skipped"
        previous = self.items
        self.items = ([dict(url=url, time=datetime.now().astimezone().isoformat(timespec="seconds"), **fields)]
                      + [row for row in self.items if row["url"] != url])[:50]
        if not self.save():
            self.items = previous
            return "failed"
        if self.window is not None and self.window.winfo_exists():
            self.refresh()
        return "saved"

    def show(self, parent, refill):
        if self.window is not None and self.window.winfo_exists():
            self.window.lift()
            self.window.focus_set()
            return
        dialog = self.window = tk.Toplevel(parent)
        dialog.title(tr(self.title))
        dialog.transient(parent.winfo_toplevel())
        dialog.geometry("720x360")
        pane = ttk.Frame(dialog, padding=10)
        pane.pack(fill="both", expand=True)
        enabled = tk.BooleanVar(dialog, value=self.enabled)
        def save_settings():
            if self.save():
                return True
            messagebox.showerror(tr(self.title), tr("无法保存历史记录。"), parent=dialog)
            return False

        def toggle():
            self.enabled = enabled.get()
            if not save_settings():
                self.enabled = not self.enabled
                enabled.set(self.enabled)

        ttk.Checkbutton(pane, text=tr("保存历史记录"), variable=enabled, command=toggle).pack(anchor="w")
        table_frame = ttk.Frame(pane)
        table_frame.pack(fill="both", expand=True, pady=6)
        table = ttk.Treeview(table_frame, columns=("time", "url"), show="headings", selectmode="browse")
        table.heading("time", text=tr("时间"))
        table.heading("url", text=tr("识别内容" if self.decoded_text else "原链接"))
        table.column("time", width=160, stretch=False)
        table.column("url", width=510)
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(side="left", fill="both", expand=True)
        snapshot = []
        if not self.decoded_text:
            detail = ttk.Label(pane, wraplength=670)
            detail.pack(fill="x", pady=(0, 6))

            def show_result(_event):
                selected = table.selection()
                row = snapshot[int(selected[0])] if selected else {}
                route = row.get("route", "")
                result = row.get("result", "")
                label = tr("GitHub 直连") if route == "direct" else route
                detail.configure(text=f"{label} · {result}" if label and result else result)

            table.bind("<<TreeviewSelect>>", show_result)

        def refresh():
            snapshot[:] = self.items
            table.delete(*table.get_children())
            for i, row in enumerate(snapshot):
                preview = row["url"].replace("\n", " ").replace("\r", " ").replace("\x00", "\\0")
                table.insert("", "end", iid=str(i), values=(row["time"][:19].replace("T", " "), preview))

        self.refresh = refresh
        refresh()

        def fill(iid):
            if iid and refill(snapshot[int(iid)]) is not False:
                dialog.destroy()

        def double_click(event):
            fill(table.identify_row(event.y))
            return "break"

        def clear():
            if self.items and messagebox.askyesno(tr(self.title), tr("清空此处的历史记录？"), parent=dialog):
                previous = self.items
                self.items = []
                if save_settings():
                    refresh()
                else:
                    self.items = previous

        buttons = ttk.Frame(pane)
        buttons.pack(fill="x")
        ttk.Button(buttons, text=tr("回填"), command=lambda: fill(table.focus())).pack(side="left")
        ttk.Button(buttons, text=tr("清空历史"), command=clear).pack(side="right")
        table.bind("<Double-1>", double_click)
        table.bind("<Return>", lambda _: fill(table.focus()))
